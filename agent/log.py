"""Episoden-Logger: log.jsonl, meta.json, Frames, current.png, optional MP4. Kein bpy."""
import json
import os
import shutil
import subprocess


class EpisodeLogger:
    def __init__(self, run_dir):
        self.run_dir = os.path.abspath(run_dir)
        self.frames_dir = os.path.join(self.run_dir, "frames")
        os.makedirs(self.frames_dir, exist_ok=True)
        self._log_path = os.path.join(self.run_dir, "log.jsonl")
        self._log = open(self._log_path, "a", encoding="utf-8")

    def frame_path(self, tick):
        return os.path.join(self.frames_dir, f"tick_{tick:04d}.png")

    def god_frame_path(self, tick):
        os.makedirs(os.path.join(self.run_dir, "frames_god"), exist_ok=True)
        return os.path.join(self.run_dir, "frames_god", f"tick_{tick:04d}.png")

    def log_tick(self, d):
        self._log.write(json.dumps(d, ensure_ascii=False) + "\n")
        self._log.flush()

    def copy_current(self, frame_path):
        cur = os.path.join(self.run_dir, "current.png")
        tmp = cur + ".tmp"
        shutil.copyfile(frame_path, tmp)
        os.replace(tmp, cur)

    def write_meta(self, d):
        path = os.path.join(self.run_dir, "meta.json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)

    def make_video(self, frames_subdir="frames", out_name="episode.mp4", fps=2):
        ff = shutil.which("ffmpeg")
        frames = os.path.join(self.run_dir, frames_subdir)
        if not ff or not os.path.isdir(frames) or not os.listdir(frames):
            return None
        out = os.path.join(self.run_dir, out_name)
        cmd = [ff, "-y", "-loglevel", "error", "-framerate", str(fps),
               "-i", os.path.join(frames, "tick_%04d.png"),
               "-vf", "scale=896:672:flags=neighbor", "-pix_fmt", "yuv420p",
               "-c:v", "libx264", "-r", str(fps), out]
        try:
            subprocess.run(cmd, check=True, timeout=180, capture_output=True)
            return out if os.path.exists(out) else None
        except Exception:  # noqa: BLE001
            return None

    def close(self):
        try:
            self._log.close()
        except Exception:  # noqa: BLE001
            pass
