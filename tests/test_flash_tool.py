import base64
import contextlib
import hashlib
import io
import os
import re
import struct
import tempfile
import unittest
from unittest import mock
import urllib.request

import ax9000_flash_tool as tool


class TestAx9000FlashToolV22(unittest.TestCase):
    def setUp(self):
        tool.set_language("tr")

    def tearDown(self):
        tool.set_language("tr")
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
        self.assertIn("sed -i '/option INITTED/d' /data/etc_new/config/xiaoqiang", cmd)
        self.assertNotIn("option INITTED 'NO'", cmd)
        self.assertIn("option PRIVACY '1'", cmd)
        self.assertIn("# clean-cn-1.0.140", cmd)
        self.assertIn("/data/etc_new/config/xiaoqiang", cmd)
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
        self.assertIn("docker_install='1'", cmd)
        self.assertNotIn("mi_docker.settings.enabled", cmd)
        # Python regex ile gercek /rom/etc/init.d/mi_docker satirlarini simule et
        line_root = "\t\t\trm -rf $MI_DOCKER_PATH"
        line_sub = "\t\trm -rf $MI_DOCKER_PATH/ca-certificates_20200601-1_all.ipk"
        pat = re.compile(r"rm -rf \$MI_DOCKER_PATH\s*$")
        self.assertIsNotNone(pat.search(line_root))
        self.assertIsNone(pat.search(line_sub))

    def test_hdr1_and_hdr2_extractor_roundtrip(self):
        fake_ubi = b"UBI#" + b"\x11\x22\x33\x44" * 256
        with tempfile.TemporaryDirectory() as td:
            # HDR1 (ofset tablosu bayt 16..48)
            bin_path = os.path.join(td, "miwifi_ra70_all_develop_1.0.140.bin")
            out_ubi = os.path.join(td, "extracted_hdr1.ubi")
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

            # HDR2 (ofset tablosu bayt 48..80 — RA70 Global 3.0.40 vb.)
            bin2_path = os.path.join(td, "miwifi_ra70_hdr2.bin")
            out2_ubi = os.path.join(td, "extracted_hdr2.ubi")
            entry2_offset = 88
            hdr2 = b"HDR2" + (b"\x00" * 44) + struct.pack("<8I", entry2_offset, 0, 0, 0, 0, 0, 0, 0)
            hdr2 = hdr2.ljust(entry2_offset, b"\x00")
            with open(bin2_path, "wb") as f:
                f.write(hdr2 + entry_hdr + fake_ubi)

            ok2, msg2 = tool.extract_ubi_from_xiaomi_bin(bin2_path, out2_ubi)
            self.assertTrue(ok2, msg2)
            with open(out2_ubi, "rb") as f:
                self.assertEqual(f.read(), fake_ubi)

            # Bozuk (UBI# baslamayan) payload reddedilmeli
            bad_bin = os.path.join(td, "bad_magic.bin")
            bad_out = os.path.join(td, "bad.ubi")
            with open(bad_bin, "wb") as f:
                f.write(hdr + entry_hdr + (b"XXXX" + b"\x00" * (len(fake_ubi) - 4)))
            ok_bad, _ = tool.extract_ubi_from_xiaomi_bin(bad_bin, bad_out)
            self.assertFalse(ok_bad)

    def test_ssh_persist_is_boot_only_and_disables_telnet(self):
        cmd = tool.build_ssh_persist_rc_local_cmd()
        self.assertNotIn("*/1 * * * *", cmd)
        self.assertNotIn("telnetd -l /bin/sh", cmd)
        self.assertIn("telnet_en=0", cmd)
        self.assertIn("killall telnetd", cmd)
        self.assertIn("sed -i '/ssh_patch\\.sh/d' /etc/crontabs/root", cmd)
        self.assertIn("NEED_COMMIT", cmd)

    def test_docker_firewall_includes_zero_window_pppoe_and_ipv6_safe_shield(self):
        cmd = tool.build_docker_firewall_cmd()
        self.assertIn("iptables -N DOCKER-USER", cmd)
        self.assertIn("iptables -I FORWARD 1 -j DOCKER-USER", cmd)
        self.assertIn("pppoe-wan", cmd)
        self.assertIn("iptables -A DOCKER-USER -j RETURN", cmd)
        self.assertIn("AX9000_WAN6_IN", cmd)
        self.assertIn("AX9000_WAN6_FWD", cmd)
        self.assertIn("-p ipv6-icmp -j ACCEPT", cmd)
        self.assertIn("--sport 547 --dport 546 -j ACCEPT", cmd)
        self.assertIn("uci set firewall.user=include", cmd)
        self.assertIn("uci set firewall.user.path='/etc/firewall.user'", cmd)
        self.assertIn("uci set firewall.user.family='any'", cmd)
        self.assertIn("uci commit firewall", cmd)
        self.assertIn("fw3 reload", cmd)

    def test_trigger_reboot_safe_tolerates_abrupt_disconnect(self):
        class DroppingSSH:
            def __init__(self):
                self.called = False

            def exec_cmd(self, cmd, timeout=5):
                self.called = True
                raise EOFError("Dropbear closed channel immediately")

        fake = DroppingSSH()
        tool.trigger_reboot_safe(fake)
        self.assertTrue(fake.called)

    def test_get_app_dir_returns_existing_directory(self):
        d = tool.get_app_dir()
        self.assertTrue(os.path.isdir(d))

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

    def test_single_file_server_falls_back_when_port_busy(self):
        import socket as _socket
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "root_1.0.140.ubi")
            with open(p, "wb") as f:
                f.write(b"BUSY_PORT_FALLBACK_TEST")

            blocker = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
            blocker.bind(("127.0.0.1", 0))
            blocker.listen(1)
            busy_port = blocker.getsockname()[1]
            try:
                srv = tool.SingleFileServer(p, bind_ip="127.0.0.1", port=busy_port)
                srv.start()
                try:
                    self.assertNotEqual(srv.port, busy_port)
                    self.assertGreater(srv.port, 0)
                    with urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/root_1.0.140.ubi", timeout=3) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertEqual(resp.read(), b"BUSY_PORT_FALLBACK_TEST")
                finally:
                    srv.stop()
            finally:
                blocker.close()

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
        self.assertIn("nvram unset flag_init_root_pwd", src)
        self.assertIn("ubidetach -d 2", src)
        self.assertIn("ubinfo -a /dev/ubi2", src)
        self.assertIn("api/xqsystem/init_info", src)

    def test_choose_language_handles_valid_empty_and_invalid_inputs(self):
        # Bos ve gecersiz girislerden sonra 2 -> English (EN)
        buf = io.StringIO()
        with mock.patch("builtins.input", side_effect=["", "xyz", "3", "2"]), contextlib.redirect_stdout(buf):
            selected = tool.choose_language()
        out = buf.getvalue()
        self.assertEqual(selected, "en")
        self.assertEqual(tool.LANG, "en")
        self.assertIn("[1] Turkce (TR)", out)
        self.assertIn("[2] English (EN)", out)
        self.assertIn("Invalid choice", out)

        # 1 -> Turkce (TR)
        buf2 = io.StringIO()
        with mock.patch("builtins.input", side_effect=["1"]), contextlib.redirect_stdout(buf2):
            selected2 = tool.choose_language()
        self.assertEqual(selected2, "tr")
        self.assertEqual(tool.LANG, "tr")

        # "en" ve "tr" kisa kodlari da kabul edilmeli
        with mock.patch("builtins.input", side_effect=["en"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tool.choose_language(), "en")
        with mock.patch("builtins.input", side_effect=["tr"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tool.choose_language(), "tr")

    def test_main_menu_language_selection_and_option_9_switch(self):
        # Baslangicta 1 (TR) -> menude [9] -> 2 (EN) -> menude 0 (Exit)
        buf = io.StringIO()
        with mock.patch("builtins.input", side_effect=["1", "9", "2", "0"]), contextlib.redirect_stdout(buf):
            tool.main()
        out = buf.getvalue()
        self.assertEqual(tool.LANG, "en")
        self.assertIn("[9] Dil Degistir (TR/EN)", out)
        self.assertIn("[9] Change Language (TR/EN)", out)
        self.assertIn("Exiting...", out)

    def test_english_ui_has_no_stray_turkish_strings(self):
        tool.set_language("en")
        buf = io.StringIO()

        class FakeRouterInfo:
            def __init__(self, ip="192.168.31.1"):
                self.info = {
                    "hardware": "RA70",
                    "rom_version": "1.0.140",
                    "countrycode": "CN",
                    "language": "Bilinmiyor",
                }

            def detect(self, timeout=4):
                return True

        class FakeDiagSSH:
            def exec_cmd(self, cmd, timeout=8):
                return (
                    "ATF=1\nBOOT_WAIT=on\nTELNET_EN=0\nBDATA_CC=CN\n"
                    "API=api.miwifi.com\nRMEM=4194304\n"
                    "FW_INC=/etc/firewall.user\nTURBO=AKTIF\n"
                    "WIPE_GUARD=AKTIF\nLEGACY_CRON=YOK\n"
                ), 0

            def close(self):
                pass

        with contextlib.redirect_stdout(buf):
            # 1) Ana menu (EN secilip cikis)
            with mock.patch("builtins.input", side_effect=["0"]):
                tool.main(prompt_lang=False)
            # 2) Mi Home ipuclari
            tool.print_mihome_tips()
            # 3) Durum & derin SSH kontrolu
            with mock.patch.object(tool, "XiaomiRouterInfo", FakeRouterInfo), \
                 mock.patch.object(tool, "test_port", side_effect=[True, True, False]), \
                 mock.patch.object(tool, "connect_ssh_session", return_value=(FakeDiagSSH(), None)):
                tool.do_check_info("192.168.31.1", "StrongPass#2026")
            # 4) Gecersiz IP, zayif sifre ve eksik imaj hata mesajlari
            tool.do_check_info("999.999.999.999")
            ok_p, msg_p = tool.validate_strong_password("123")
            self.assertFalse(ok_p)
            print(msg_p)
            _, _, err_ubi = tool.prepare_verified_ubi(search_dirs=[tempfile.gettempdir()])
            if err_ubi:
                print(err_ubi)
            with mock.patch.object(tool, "test_port", return_value=False):
                _, ssh_err = tool.connect_ssh_session("192.168.31.1", "x")
                print(ssh_err)

        # ANSI renk kodlarini temizle
        plain = re.sub(r"\x1b\[[0-9;]*m", "", buf.getvalue())
        self.assertIn("ROUTER STATUS AND SECURITY CHECK", plain)
        self.assertIn("ACTIVE", plain)
        self.assertIn("NONE (Clean)", plain)
        self.assertIn("Unknown", plain)
        self.assertIn("CLOSED (Safe)", plain)
        self.assertIn("Change Language (TR/EN)", plain)

        forbidden_tr = (
            "Lutfen",
            "Modem",
            "Sifre",
            "Gecersiz",
            "Bilinmiyor",
            "ACIK",
            "KAPALI",
            "AKTIF",
            "PASIF",
            "YOK",
            "VAR",
            "Yukselt",
            "Cikis",
            "Dil Degistir",
            "Bolge",
            "Yazilim",
            "Guvenlik",
            "Kapatma",
            "Kalici",
            "HATA",
        )
        for token in forbidden_tr:
            self.assertNotRegex(
                plain,
                rf"\b{re.escape(token)}\b",
                f"EN UI ciktisinda Turkce ifade kalmis: {token!r}",
            )

    def test_router_shell_builders_are_byte_identical_across_languages(self):
        tool.set_language("tr")
        tr_outputs = {
            "ssh_block": tool.build_ssh_persist_block(),
            "ssh_rc": tool.build_ssh_persist_rc_local_cmd(),
            "clean_etc": tool.build_prepare_clean_etc_cmd(1, 0, 1),
            "mi_docker": tool.build_mi_docker_patch_cmd(),
            "firewall": tool.build_docker_firewall_cmd(),
        }
        tool.set_language("en")
        en_outputs = {
            "ssh_block": tool.build_ssh_persist_block(),
            "ssh_rc": tool.build_ssh_persist_rc_local_cmd(),
            "clean_etc": tool.build_prepare_clean_etc_cmd(1, 0, 1),
            "mi_docker": tool.build_mi_docker_patch_cmd(),
            "firewall": tool.build_docker_firewall_cmd(),
        }
        self.assertEqual(tr_outputs, en_outputs)


if __name__ == "__main__":
    unittest.main()
