import cv2
import numpy as np
import time
import subprocess
import threading
import Subsystem_Libraries.Coms.FFmpegVideo as FFmpegVideo


streamer = FFmpegVideo.FFmpegSender(
    ip="127.0.0.1",
    port=5000,
    width=640,
    height=480,
    fps=30,
    bitrate="900k",
    start=True
)

cap = cv2.VideoCapture(0)

try:
    while True:
        ret, frame = cap.read()

        if not ret:
            print("Failed to capture frame")
            continue

        # Send the frame to the FFmpeg sender
        streamer.send_frame(frame)
except KeyboardInterrupt:
    print("Stopping the stream...")
finally:
    streamer.stop_stream()
    cap.release()