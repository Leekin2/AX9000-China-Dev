import base64
import hashlib
import os
import re
import struct
import tempfile
import unittest
import urllib.request

import ax9000_flash_tool as tool


class TestAx9000FlashToolV21(unittest.TestCase):
    def test_validate_ipv4(self):
        self.assertTrue(tool.validate_ipv4("192.168.31.1"))
        self.assertTrue(tool.validate_ipv4("10.0.0.1"))
        self.assertFalse(tool.validate_ipv4("192.168.31.999"))
        self.assertFalse(tool.validate_ipv4("192.168.31.1; rm -rf /"))
        self.assertFalse(tool.validate_ipv4(""))

    def test_validate_strong_password(self):
        for weak in ("", "root", "admin", "123456", "12345678", "short7", "bad\npass123"):
            ok, _ = tool.validate_strong_password(weak)
            self.assertFalse(ok, f"Zayif sifre reddedilmeliydi: {weak!r}")
        ok, msg = tool.validate_strong_password("Ax9000!Strong#2026")
        self.assertTrue(ok, msg)

    def test_sh_quote_prevents_injection(self):
        q = tool.sh_quote("a'; reboot; #")
        self.assertTrue(q.startswith("'") and q.endswith("'"))

    def test_extract_sha256_from_output(self):
        h = "3fcb6f0c45c5a9fae4fc5ce3f9562a4d608c7b83d6d4ce05bbcfb9009d5ef81c"
        self.assertEqual(tool.extract_sha256_from_output(f"{h}  /tmp/root_1.0.140.ubi\n"), h)
        self.assertEqual(tool.extract_sha256_from_output(f"SHA256(/tmp/root_1.0.140.ubi)= {h.upper()}\n"), h)
        self.assertIsNone(tool.extract_sha256_from_output("error: file not found"))

    def test_parse_ubinfo_all_extracts_kernel_and_rootfs_vol_ids(self):
        # Gercek AX9000 `ubinfo -a /dev/ubi0` ciktisi formati
        sample = (
            "ubi2\n"
            "Volumes count:                           3\n"
            "Volume ID:   0 (on ubi2)\n"
            "Name:        kernel\n"
            "Volume ID:   1 (on ubi2)\n"
            "Name:        ubi_rootfs\n"
            "Volume ID:   2 (on ubi2)\n"
            "Name:        rootfs_data\n"
        )
        cnt, vols = tool.parse_ubinfo_volumes(sample)
        self.assertEqual(cnt, 3)
        self.assertEqual(vols["kernel"], 0)
        self.assertEqual(vols["ubi_rootfs"], 1)

        # -a olmadan calistirilan cikti bos hacim haritasi donmeli (guvenlik reddi)
        no_flag = "ubi2\nVolumes count: 2\nPresent volumes: 0, 1\n"
        cnt2, vols2 = tool.parse_ubinfo_volumes(no_flag)
        self.assertEqual(cnt2, 2)
        self.assertNotIn("kernel", vols2)

    def test_prepare_clean_etc_cmd_preserves_ssh_and_dual_boot_backup(self):
        cmd = tool.build_prepare_clean_etc_cmd(rootfs_vol_id=1, active_slot=0, target_slot=1)
        self.assertIn("ubiblock --create", cmd)
        self.assertIn("mount -t squashfs -o ro", cmd)
        self.assertIn('/data/etc_new/init.d/dropbear', cmd)
        self.assertIn('= "XXXXXX"', cmd)
        self.assertIn("/etc/shadow", cmd)
        self.assertIn("chmod 0600 /data/etc_new/shadow", cmd)
        self.assertIn("mv /data/etc /data/etc_bak", cmd)
        self.assertIn("with_os_0", cmd)
        self.assertIn("with_os_1", cmd)
        self.assertIn("telnet_en=0", cmd)
        self.assertIn("CLEAN_CN_ETC_READY=1", cmd)

    def test_mi_docker_patch_only_targets_root_wipe_not_subpaths(self):
        cmd = tool.build_mi_docker_patch_cmd()
        self.assertIn("[[:space:]]*$", cmd)
        # Python regex ile gercek /rom/etc/init.d/mi_docker satirlarini simule et
        line_root = "\t\t\trm -rf $MI_DOCKER_PATH"
        line_sub = "\t\trm -rf $MI_DOCKER_PATH/ca-certificates_20200601-1_all.ipk"
        pat = re.compile(r"rm -rf \$MI_DOCKER_PATH\s*$")
        self.assertIsNotNone(pat.search(line_root))
        self.assertIsNone(pat.search(line_sub))

    def test_hdr1_extractor_roundtrip(self):
        fake_ubi = b"UBI#" + b"\x11\x22\x33\x44" * 256
        with tempfile.TemporaryDirectory() as td:
            bin_path = os.path.join(td, "miwifi_ra70_all_develop_1.0.140.bin")
            out_ubi = os.path.join(td, "extracted.ubi")

            entry_offset = 64
            hdr = b"HDR1" + struct.pack("<IIHH", 0, 0, 0, 0) + struct.pack("<8I", entry_offset, 0, 0, 0, 0, 0, 0, 0)
            hdr = hdr.ljust(entry_offset, b"\x00")
            entry_hdr = struct.pack("<IIIHH32s", 0x0000BABE, 0, len(fake_ubi), 0, 0, b"root.ubi".ljust(32, b"\x00"))
            with open(bin_path, "wb") as f:
                f.write(hdr + entry_hdr + fake_ubi)

            ok, msg = tool.extract_ubi_from_xiaomi_bin(bin_path, out_ubi)
            self.assertTrue(ok, msg)
            with open(out_ubi, "rb") as f:
                self.assertEqual(f.read(), fake_ubi)

    def test_ssh_persist_is_boot_only_and_disables_telnet(self):
        cmd = tool.build_ssh_persist_rc_local_cmd()
        self.assertNotIn("*/1 * * * *", cmd)
        self.assertNotIn("telnetd -l /bin/sh", cmd)
        self.assertIn("telnet_en=0", cmd)
        self.assertIn("killall telnetd", cmd)
        self.assertIn("sed -i '/ssh_patch\\.sh/d' /etc/crontabs/root", cmd)
        self.assertIn("NEED_COMMIT", cmd)

    def test_docker_firewall_includes_firewall_user_and_ipv6_shield(self):
        cmd = tool.build_docker_firewall_cmd()
        self.assertIn("uci set firewall.user=include", cmd)
        self.assertIn("uci set firewall.user.path='/etc/firewall.user'", cmd)
        self.assertIn("uci commit firewall", cmd)
        self.assertIn("fw3 reload", cmd)
        self.assertIn("DOCKER-USER", cmd)
        self.assertIn("ip6tables", cmd)

    def test_single_file_server_binds_specific_ip_and_serves_only_ubi(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "root_1.0.140.ubi")
            payload = b"TEST_UBI_PAYLOAD_123456"
            with open(p, "wb") as f:
                f.write(payload)

            srv = tool.SingleFileServer(p, bind_ip="127.0.0.1", port=0)
            srv.start()
            try:
                self.assertEqual(srv.httpd.server_address[0], "127.0.0.1")
                url_ok = f"http://127.0.0.1:{srv.port}/root_1.0.140.ubi"
                with urllib.request.urlopen(url_ok, timeout=3) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.read(), payload)

                url_404 = f"http://127.0.0.1:{srv.port}/other"
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(url_404, timeout=3)
                self.assertEqual(ctx.exception.code, 404)
            finally:
                srv.stop()

    def test_download_router_file_verified_success_and_mismatch(self):
        raw = b"BDATA_BINARY_CONTENT_TEST" * 16
        good_sha = hashlib.sha256(raw).hexdigest()
        b64_raw = base64.b64encode(raw).decode("ascii")

        class FakeSSH:
            def __init__(self, sha_resp, b64_resp):
                self.sha_resp = sha_resp
                self.b64_resp = b64_resp

            def exec_cmd(self, cmd, timeout=30):
                if "sha256" in cmd:
                    return f"SHA256(/data/bdata_backup_original.bin)= {self.sha_resp}\n", 0
                if "base64" in cmd:
                    return self.b64_resp, 0
                return "", 1

        with tempfile.TemporaryDirectory() as td:
            out_ok = os.path.join(td, "bdata_ok.bin")
            ok, info = tool.download_router_file_verified(
                FakeSSH(good_sha, b64_raw), "/data/bdata_backup_original.bin", out_ok
            )
            self.assertTrue(ok, info)
            self.assertEqual(info, good_sha)
            with open(out_ok, "rb") as f:
                self.assertEqual(f.read(), raw)

            out_bad = os.path.join(td, "bdata_bad.bin")
            ok2, _ = tool.download_router_file_verified(
                FakeSSH("0" * 64, b64_raw), "/data/bdata_backup_original.bin", out_bad
            )
            self.assertFalse(ok2)
            self.assertFalse(os.path.exists(out_bad))

    def test_requirements_pins_paramiko_v3_for_dropbear_ssh_rsa(self):
        req_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "requirements.txt")
        with open(req_path, "r", encoding="utf-8") as f:
            req = f.read()
        self.assertIn("paramiko>=3.4.0,<4.0.0", req)

    def test_no_unsafe_legacy_patterns_in_source(self):
        src_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ax9000_flash_tool.py")
        with open(src_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("set_sys_time", src)
        self.assertNotIn("19553", src)
        self.assertNotIn("telnetd -l /bin/sh", src)
        self.assertNotIn("*/1 * * * *", src)
        self.assertNotIn("nvram set flag_format_overlay=1", src)
        self.assertIn("nvram set flag_format_overlay=0", src)
        self.assertIn("ubinfo -a /dev/ubi2", src)
        self.assertIn("api/xqsystem/init_info", src)


if __name__ == "__main__":
    unittest.main()
