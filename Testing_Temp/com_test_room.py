from Subsystem_Libraries.Coms import SimpleSocket
from Subsystem_Libraries.Handheld_Controls import Xbox_Controller as xbc
import time


server = SimpleSocket.SocketServer("0.0.0.0", 44444)
controller = xbc.setUpController()
while True:
    try:
        ljh, ljv, rjh, rjv, lt, rt, A, B, X, Y, lb, rb, back, start, ljb, rjb, dpl, dpr, dpu, dpd = xbc.getInput(controller)
        SimpleSocket.send_data(str(X)+str(Y), ("localhost", 55555))
        if server.get_data() is not None:
            print(server.get_data())
            server.clear_data()
        time.sleep(0.1)

    except KeyboardInterrupt:
        server.close()
        break
