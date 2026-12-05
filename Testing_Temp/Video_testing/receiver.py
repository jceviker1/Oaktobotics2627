# receiver_ffmpeg.py - runs on the LAPTOP
# Same idea as receiver_lowlatency.py, but the stream is decoded by an FFmpeg
# program we launch ourselves, instead of by OpenCV. That lets us set decoder
# options (like "low delay" and "1 thread") that OpenCV does not pass through.
# Python then just reads the decoded raw frames from FFmpeg and shows them.
#
# Requirements:
#   pip install opencv-python
#   FFmpeg installed and on your PATH

import subprocess
import threading
import time
import cv2
import numpy as np

# ----- SETTINGS (change these) -----
PORT = 5000         # must match the sender
WIDTH = 640         # MUST match the size the sender prints ("Camera running at ...")
HEIGHT = 480
BITS = 20           # how many bits of the timestamp are being sent (must match the sender)
SHOW_LATENCY = True # read the send-time from each frame and show the difference

# ----- START FFMPEG -----
# FFmpeg receives the UDP stream, decodes it, and writes raw BGR pixels to its output
# ("-"), which Python reads.
ffmpeg_cmd = [
    "ffmpeg",
    "-loglevel", "error",           # only show errors

    # --- INPUT options (these must come BEFORE "-i") ---
    #"-fflags", "nobuffer",          # don't buffer incoming packets
    "-flags", "low_delay",          # decoder: output frames as soon as possible
    "-probesize", "32",             # don't read lots of data to guess the format
    #"-analyzeduration", "0",        # don't spend time analyzing the stream
    #"-threads", "1",                # decode on one thread (multi-threaded decoding delays frames)
    "-i", f"udp://0.0.0.0:{PORT}",  # listen for UDP packets on all network interfaces

    # --- OUTPUT: raw frames to stdout ---
    "-fps_mode", "passthrough",     # don't duplicate or drop frames
    "-f", "rawvideo",
    "-pix_fmt", "bgr24",            # OpenCV's pixel format
    "-",                            # "-" = write to stdout (what Python reads)
]
ffmpeg = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE)

frame_size = WIDTH * HEIGHT * 3    # bytes in one frame (3 bytes per pixel)

# ----- BACKGROUND READER -----
# Reads each decoded frame as soon as FFmpeg produces it and keeps ONLY the newest.
latest_frame = None
running = True

def reader():
    global latest_frame, running
    while running:
        data = ffmpeg.stdout.read(frame_size)     # wait for one full frame of bytes
        if len(data) < frame_size:                # FFmpeg stopped (stream ended or error)
            running = False
            break
        # Turn the bytes into an image. .copy() makes it editable so we can draw on it.
        latest_frame = np.frombuffer(data, np.uint8).reshape((HEIGHT, WIDTH, 3)).copy()

thread = threading.Thread(target=reader, daemon=True)
thread.start()

# ----- READ THE SEND-TIME BACK OUT OF A FRAME -----
def read_stamp(frame):
    """Reads the row of black/white squares the sender drew and returns the number."""
    block = WIDTH // BITS
    stamp = 0
    for i in range(BITS):
        x0 = i * block + block // 4
        x1 = (i + 1) * block - block // 4
        y0 = block // 4
        y1 = block - block // 4
        if frame[y0:y1, x0:x1].mean() > 127:       # bright square = bit is 1
            stamp |= (1 << i)
    return stamp

recent = []          # last 30 latency readings

print(f"Listening on port {PORT} ... press q in the video window (or Ctrl+C) to stop")

# ----- MAIN LOOP: show the newest frame -----
last_shown = None
try:
    while running:
        frame = latest_frame
        if frame is None or frame is last_shown:
            cv2.waitKey(1)
            continue
        last_shown = frame

        if SHOW_LATENCY:
            now = int(time.time() * 1000) % (2 ** BITS)
            sent = read_stamp(frame)
            latency = (now - sent) % (2 ** BITS)

            recent.append(latency)
            if len(recent) > 30:
                recent.pop(0)
            average = sum(recent) / len(recent)

            cv2.putText(frame, f"Latency: {latency} ms", (10, 90),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
            cv2.putText(frame, f"Avg (30 frames): {average:.0f} ms", (10, 140),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)

        cv2.imshow("Robot Camera", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
except KeyboardInterrupt:
    pass
finally:
    print("cleaning up")
    running = False
    ffmpeg.kill()                  # stop FFmpeg
    ffmpeg.wait()
    cv2.destroyAllWindows()
    print("Stopped")