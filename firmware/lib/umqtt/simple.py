# /firmware/lib/umqtt/simple.py
# A simple, lightweight MQTT client for MicroPython

import usocket as socket
import ustruct as struct
from ubinascii import hexlify


class MQTTException(Exception):
    pass


class MQTTClient:

    def __init__(self, client_id, server, port=0, user=None, password=None, keepalive=0,
                 ssl=False, ssl_params=None):
        if port == 0:
            port = 8883 if ssl else 1883
        self.client_id = client_id
        self.sock = None
        self.server = server
        self.port = port
        self.ssl = ssl
        self.ssl_params = ssl_params if ssl_params else {}
        self.pid = 0
        self.cb = None
        self.user = user
        self.pswd = password
        self.keepalive = keepalive
        self.lw_topic = None
        self.lw_msg = None
        self.lw_qos = 0
        self.lw_retain = False

    def _send_str(self, s):
        self.sock.write(struct.pack("!H", len(s)))
        self.sock.write(s)

    def _recv_len(self):
        n = 0
        sh = 0
        while 1:
            b = self.sock.read(1)[0]
            n |= (b & 0x7F) << sh
            if not b & 0x80:
                return n
            sh += 7

    def set_callback(self, f):
        self.cb = f

    def set_last_will(self, topic, msg, retain=False, qos=0):
        self.lw_topic = topic
        self.lw_msg = msg
        self.lw_retain = retain
        self.lw_qos = qos

    def connect(self, clean_session=True):
        self.sock = socket.socket()
        addr = socket.getaddrinfo(self.server, self.port)[0][-1]
        self.sock.connect(addr)
        if self.ssl:
            import ussl
            self.sock = ussl.wrap_socket(self.sock, **self.ssl_params)

        premsg = bytearray(b"\x10\0\0\0\0\0")
        msg = bytearray(b"\x04MQTT\x04\x02\0\0")

        sz = 10 + 2 + len(self.client_id)
        msg[6] = clean_session << 1
        if self.user is not None:
            sz += 2 + len(self.user) + 2 + len(self.pswd)
            msg[6] |= 0xC0
        if self.keepalive:
            msg[7] |= (self.keepalive >> 8) & 0x00FF
            msg[8] |= self.keepalive & 0x00FF
        if self.lw_topic:
            sz += 2 + len(self.lw_topic) + 2 + len(self.lw_msg)
            msg[6] |= 0x04 | (self.lw_qos & 0x01) << 3 | (self.lw_qos & 0x02) << 3
            msg[6] |= self.lw_retain << 5

        i = 1
        while sz > 0x7F:
            premsg[i] = (sz & 0x7F) | 0x80
            sz >>= 7
            i += 1
        premsg[i] = sz

        self.sock.write(premsg[:i + 1])
        self.sock.write(msg)
        self._send_str(self.client_id)
        if self.lw_topic:
            self._send_str(self.lw_topic)
            self._send_str(self.lw_msg)
        if self.user is not None:
            self._send_str(self.user)
            self._send_str(self.pswd)

        resp = self.sock.read(4)
        if resp[0] != 0x20 or resp[1] != 0x02:
            raise MQTTException(resp[0])
        if resp[3] != 0:
            raise MQTTException(resp[3])
        return resp[2] & 1

    def disconnect(self):
        self.sock.write(b"\xE0\0")
        self.sock.close()

    def ping(self):
        self.sock.write(b"\xC0\0")

    def publish(self, topic, msg, retain=False, qos=0):
        pkt = bytearray(b"\x30\0\0\0")
        pkt[0] |= qos << 1 | retain
        sz = 2 + len(topic) + len(msg)
        if qos > 0:
            sz += 2

        i = 1
        while sz > 0x7F:
            pkt[i] = (sz & 0x7F) | 0x80
            sz >>= 7
            i += 1
        pkt[i] = sz

        self.sock.write(pkt[:i + 1])
        self._send_str(topic)
        if qos > 0:
            self.pid = (self.pid + 1) & 0xFFFF
            struct.pack_into("!H", pkt, 0, self.pid)
            self.sock.write(pkt[0:2])
        self.sock.write(msg)

    def subscribe(self, topic, qos=0):
        pkt = bytearray(b"\x82\0\0\0")
        self.pid = (self.pid + 1) & 0xFFFF
        struct.pack_into("!H", pkt, 1, self.pid)
        sz = 2 + 2 + len(topic) + 1

        i = 1
        while sz > 0x7F:
            pkt[i] = (sz & 0x7F) | 0x80
            sz >>= 7
            i += 1
        pkt[i] = sz

        self.sock.write(pkt[:i + 1])
        self._send_str(topic)
        self.sock.write(qos.to_bytes(1, "little"))
        while 1:
            op = self.wait_msg()
            if op == 0x90:
                resp = self.sock.read(4)
                if resp[1] != (self.pid & 0xFF) or resp[2] != (self.pid >> 8):
                    raise MQTTException(b"PID mismatch")
                if resp[3] == 0x80:
                    raise MQTTException(b"Subscription failed")
                return

    def wait_msg(self):
        res = self.sock.read(1)
        if res is None or res == b"":
            return None
        if res == b"\xD0":  # PINGRESP
            self.sock.read(1)
            return None

        op = res[0]
        if op & 0xF0 != 0x30:
            return op

        sz = self._recv_len()
        topic_len = self.sock.read(2)
        topic_len = (topic_len[0] << 8) | topic_len[1]
        topic = self.sock.read(topic_len)
        sz -= topic_len + 2
        if op & 0x06:
            pid = self.sock.read(2)
            pid = (pid[0] << 8) | pid[1]
            sz -= 2

        msg = self.sock.read(sz)
        if self.cb:
            self.cb(topic, msg)

        if op & 0x06 == 0x02:
            self.sock.write(b"\x40\x02")
            self.sock.write(pid)
        elif op & 0x06 == 0x04:
            raise MQTTException(b"QoS 2 unsupported")
        return op

    def check_msg(self):
        self.sock.setblocking(False)
        return self.wait_msg()
