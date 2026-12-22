import os
import shutil
import subprocess
import tempfile
import unittest

root = os.path.join(os.path.dirname(__file__), "..")
SCRIPT = os.path.join(root, "lib", "scripts", "mbwl-ripper")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "no ffmpeg")
class RipperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        stubs = os.path.join(self.tmp, "bin")
        os.makedirs(stubs)
        for name in ("notify-send", "notify-send.sh"):
            path = os.path.join(stubs, name)
            with open(path, "w") as f:
                f.write("#!/bin/sh\n")
            os.chmod(path, 0o755)
        self.env = {**os.environ, "PATH": stubs + os.pathsep + os.environ["PATH"],
                    "XDG_STATE_HOME": os.path.join(self.tmp, "state")}
        self.out = os.path.join(self.tmp, "out")

    def video(self, parts, pix_fmt="yuv420p"):
        """One second per part, each a lavfi source."""
        path = os.path.join(self.tmp, "clip.mkv")
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for part in parts:
            src, comma, extra = part.partition(",")
            src += f"{':' if '=' in src else '='}size=64x64:rate=5:duration=1"
            cmd += ["-f", "lavfi", "-i", src + comma + extra]
        cmd += ["-filter_complex", f"concat=n={len(parts)}", "-c:v", "ffv1", "-pix_fmt", pix_fmt, path]
        subprocess.run(cmd, check=True)
        return path

    def rip(self, video, filter="1", dedup="0"):
        args = [video, self.out, "clip", "1", "0", "0", filter, "12", "12", dedup, "60", "date"]
        subprocess.run([SCRIPT, "job", *args], env=self.env, check=True, capture_output=True)
        with open(os.path.join(self.tmp, "state", "mabox-labwc-ce", "ripper", "dir")) as f:
            project = f.read().strip()
        return project, sorted(os.listdir(os.path.join(project, "avif")))

    def test_frames_and_second_run(self):
        video = self.video(["testsrc", "testsrc", "testsrc"])
        project, frames = self.rip(video)
        self.assertEqual(frames, [f"clip_{n:06d}.avif" for n in (1, 2, 3)])
        self.assertEqual(os.path.basename(project), "clip")
        self.assertEqual(os.path.basename(self.rip(video)[0]), "clip-2")

    def test_black_and_white_are_dropped(self):
        for pix_fmt in ("yuv420p", "yuv420p10le"):
            video = self.video(["color=c=black", "testsrc", "color=c=white"], pix_fmt)
            self.assertEqual(len(self.rip(video)[1]), 1, pix_fmt)
            self.assertEqual(len(self.rip(video, filter="0")[1]), 3, pix_fmt)

    def test_unreadable_video_is_reported(self):
        folder = os.path.join(self.tmp, "season")
        os.makedirs(folder)
        shutil.move(self.video(["testsrc"]), folder)
        with open(os.path.join(folder, "broken.mkv"), "w") as f:
            f.write("not a video")
        with open(os.path.join(self.tmp, "bin", "notify-send.sh"), "w") as f:
            f.write(f'#!/bin/sh\necho "$@" > "{self.tmp}/note"\n')
        self.assertEqual(len(self.rip(folder)[1]), 1)
        with open(os.path.join(self.tmp, "note")) as f:
            self.assertIn("1 unreadable videos", f.read())

    def test_title_cards_are_dropped(self):
        video = self.video(["color=c=black,drawbox=0:0:12:12:white:fill", "testsrc",
                            "color=c=white,drawbox=0:0:12:12:black:fill"])
        self.assertEqual(len(self.rip(video)[1]), 1)

    def test_several_videos(self):
        first = os.path.join(self.tmp, "a one.mkv")
        os.rename(self.video(["testsrc"]), first)
        second = os.path.join(self.tmp, "b two.mkv")
        os.rename(self.video(["testsrc", "testsrc"]), second)
        self.assertEqual(len(self.rip(f"{second}|{first}")[1]), 3)

    def test_near_duplicates(self):
        video = self.video(["color=c=red", "color=c=red", "color=c=red"])
        self.assertEqual(len(self.rip(video)[1]), 3)
        self.assertEqual(len(self.rip(video, dedup="1")[1]), 1)


if __name__ == "__main__":
    unittest.main()
