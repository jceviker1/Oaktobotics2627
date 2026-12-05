# Requirements:
#   FFmpeg installed and on your PATH


import cv2           # OpenCV: reads frames from the camera
import subprocess    # lets Python launch FFmpeg as a separate program
import time          # used for the timestamp drawn on each frame

# ----- SETTINGS (change these) -----
LAPTOP_IP = "127.0.0.1"     # IPv4 of the destination (127.0.0.1 = this same machine)
PORT = 5000                 # must match the receiver
CAMERA_INDEX = 0            # 0 = first camera
WIDTH = 640                 
HEIGHT = 480
FPS = 60                    
BITRATE = "900k"              # average video bandwidth in bits
SHOW_TIMESTAMP = True       # hide the send-time in each frame (set False when you are done testing)
BITS = 20                   # how many bits of the timestamp to send (must match the receiver)

# ----- OPEN THE CAMERA -----


cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)     # DirectShow is faster format than the default. Only works on Windows. Use cv2.CAP_V4L2 on Linux.
if not cap.isOpened():
    raise SystemExit("Could not open camera")

# Ask the camera for compressed MJPG video. Many webcams can only do 30 fps at 720p
# in MJPG; the uncompressed default is often much slower and adds delay.
# NOTE: this must be set BEFORE the width/height.
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
cap.set(cv2.CAP_PROP_FPS, FPS)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)     # keep only the newest frame (some cameras ignore this)

# Read one frame to find out the REAL size the camera is giving us.
ok, frame = cap.read()
if not ok:
    raise SystemExit("Could not read a frame from the camera")
height, width = frame.shape[:2]
print(f"Camera running at {width}x{height}, driver says {cap.get(cv2.CAP_PROP_FPS):.0f} fps")

# ----- START FFMPEG -----
ffmpeg_cmd = [
    "ffmpeg",
    "-loglevel", "error",               # only show errors

    # --- INPUT: raw frames from Python ---
    "-f", "rawvideo",                   # only video, no audio
    "-pix_fmt", "bgr24",                # OpenCV's pixel format
    "-s", f"{width}x{height}",          # frame size
    "-r", str(FPS),                     # frame rate
    "-i", "-",                          # read from stdin (standard input)

    # --- ENCODING: lowest-delay H.264 settings ---
    "-c:v", "libx264",                  # H.264 encoder
    "-preset", "ultrafast",             # fastest encoder preset
    "-tune", "zerolatency",             # no lookahead, no frame reordering
    #"-bf", "0",                         # no B-frames (lower latency, but less efficient compression)
    "-pix_fmt", "yuv420p",              # pixel format for H.264
    "-g", str(FPS),                 # a keyframe every 1 seconds
    "-b:v", BITRATE,                    # target bitrate
    "-maxrate", BITRATE,                # together with -bufsize, keeps the rate-control buffer small
    "-bufsize", "250k",                 # bigger = smoother quality but more delay

    # --- OUTPUT: send every packet immediately ---    
    "-flush_packets", "1",              # write each packet right away
    #"-muxdelay", "0",                   # remove MPEG-TS's default 0.7 s delay
    #"-muxpreload", "0",
    "-f", "mpegts",
    f"udp://{LAPTOP_IP}:{PORT}?pkt_size=1316",  # Fits 7 118-bit packets evenly into an Ethernet frame
]

ffmpeg = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

# ----- MAIN LOOP -----
print(f"Streaming to {LAPTOP_IP}:{PORT} ... press Ctrl+C to stop")
try:
    while True:
        if SHOW_TIMESTAMP:            
            # Current time in milliseconds, wrapped so it fits in BITS bits.
            stamp = int(time.time() * 1000) % (2 ** BITS)

            ok, frame = cap.read()               # grab the next frame
            if not ok:
                break

            # Draw the number as a row of black/white squares along the top of the frame
            # (a simple barcode). White square = bit is 1, black square = bit is 0.
            # Big squares survive video compression, so the receiver can read them back.
            block = width // BITS                      # size of each square in pixels
            for i in range(BITS):
                colour = 255 if (stamp >> i) & 1 else 0
                cv2.rectangle(frame, (i * block, 0), ((i + 1) * block - 1, block - 1),
                              (colour, colour, colour), -1)   # -1 = filled
        ffmpeg.stdin.write(frame.tobytes())  # push the raw pixels into FFmpeg

        
except KeyboardInterrupt:
    pass
except BrokenPipeError:
    print("FFmpeg closed unexpectedly")
finally:
    print("cleaning up")
    cap.release()
    if ffmpeg.stdin:
        ffmpeg.stdin.close()
    ffmpeg.wait()
    print("Stopped")