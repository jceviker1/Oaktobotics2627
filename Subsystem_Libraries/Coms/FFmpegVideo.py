import subprocess
import threading
import time
import cv2
import numpy as np

class FFmpegSender:
    def __init__(self, ip, port, width, height, fps, bitrate, start=True):
        self.ip = ip
        self.port = port
        self.width = width
        self.height = height
        self.fps = fps
        self.bitrate = bitrate
        self.stream = None

        if start:
            self.start_stream()

    def start_stream(self):
        ffmpeg_cmd = [
            "ffmpeg",
            "-loglevel", "error",                   # only show errors

            # --- INPUT ---
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",                    # OpenCV's pixel format
            "-s", f"{self.width}x{self.height}",    # frame size
            "-r", str(self.fps),                    # frame rate
            "-i", "-",                              # read from stdin (standard input)

            # --- ENCODING ---
            "-c:v", "libx264",                      # H.264 encoder
            "-preset", "ultrafast",                 # fastest encoder preset
            "-tune", "zerolatency",                 # no lookahead, no frame reordering
            "-pix_fmt", "yuv420p",                  # pixel format for H.264
            "-g", str(self.fps),                    # a keyframe every 1 second
            "-b:v", self.bitrate,                   # target bitrate
            "-maxrate", self.bitrate,               # together with -bufsize, keeps the rate-control buffer small
            "-bufsize", "250k",                     # bigger = smoother quality but more delay

            # --- OUTPUT ---
            "-f", "mpegts",
            f"udp://{self.ip}:{self.port}?pkt_size=1316",  # Fits 7 118-bit packets evenly into an Ethernet frame
        ]

        self.stream = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    def stop_stream(self):
        if self.stream:
            self.stream.terminate()
            self.stream.wait()

    def send_frame(self, frame):
        if self.stream:
            self.stream.stdin.write(frame.tobytes())

class FFmpegReceiver:
    def __init__(self, port, height, width, ip="0.0.0.0", start=True):
        self.ip = ip        # listen on all interfaces by default
        self.port = port
        self.height = height
        self.width = width
        self.frame_size = self.height * self.width * 3  # bytes in one frame (3 bytes per pixel)

        self.stream = None
        self.latest_frame = None

        if start:
            self.start_stream()

    def start_stream(self):
        ffmpeg_cmd = [
        "ffmpeg",
        "-loglevel", "error",           # only show errors

        # --- INPUT options (these must come BEFORE "-i") ---
        "-flags", "low_delay",          # decoder: output frames as soon as possible
        "-probesize", "32",             # don't read lots of data to guess the format
        "-i", f"udp://{self.ip}:{self.port}",  # listen for UDP packets on all network interfaces

        # --- OUTPUT: raw frames to stdout ---
        "-fps_mode", "passthrough",     # don't duplicate or drop frames
        "-f", "rawvideo",               # format for raw video output
        "-pix_fmt", "bgr24",            # OpenCV's pixel format
        "-",                            # "-" = write to stdout (what Python reads)
        ]
        self.stream = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE)
        thread = threading.Thread(target=self.listener, daemon=True)
        thread.start()

    def listener(self):
        global running
        running = True
        while running:
            data = self.stream.stdout.read(self.frame_size)     # wait for one full frame of bytes
            if len(data) < self.frame_size:                # FFmpeg stopped (stream ended or error)
                running = False
                break
            # Turn the bytes into an image. .copy() makes it editable so we can draw on it.
            self.latest_frame = np.frombuffer(data, np.uint8).reshape((self.height, self.width, 3)).copy()

    def stop_stream(self):
        global running
        if self.stream:
            running = False
            self.stream.terminate()
            self.stream.wait()

    def get_frame(self):
        return self.latest_frame