import ctypes

VID, PID = 0x1044, 0x7A3B
IFACE = 3
EP_OUT = 0x06
EP_IN = 0x85

# Key ID reference ( aero-keyboard/keyboard/keys.rb)
# RGB controller slot order. See protocol references in README.
SLOTS = """
_ _ _ _ _ _ _ left_ctrl
left_shift caps_lock tab tilde escape fn backslash a
q d1 f1 super z s w d2
f2 left_alt x d e d3 f3 _
c f r d4 f4 _ v g
t d5 f5 space b h y d6
f6 _ n j u d7 f7 _
m k i d8 f8 right_alt comma l
o d9 f9 app full_stop semi p d0
f10 right_ctrl slash apostrophe left_square_bracket hyphen f11 _
_ _ right_square_bracket equals f12 left right_shift sharp
_ _ pause down up enter _ backspace
delete right num_1 num_4 num_7 num_lock _ num_0
num_2 num_5 num_8 num_slash _ num_del num_3 num_6
num_9 num_asterisk _ num_enter _ num_plus _ num_minus
"""
KEYS = {name: i for i, name in enumerate(SLOTS.split()) if name != "_"}
GRID = [
    [
        "escape",
        "f1",
        "f2",
        "f3",
        "f4",
        "f5",
        "f6",
        "f7",
        "f8",
        "f9",
        "f10",
        "f11",
        "f12",
    ],
    [
        "tilde",
        "d1",
        "d2",
        "d3",
        "d4",
        "d5",
        "d6",
        "d7",
        "d8",
        "d9",
        "d0",
        "hyphen",
        "equals",
        "backspace",
    ],
    [
        "tab",
        "q",
        "w",
        "e",
        "r",
        "t",
        "y",
        "u",
        "i",
        "o",
        "p",
        "left_square_bracket",
        "right_square_bracket",
        "backslash",
    ],
    [
        "caps_lock",
        "a",
        "s",
        "d",
        "f",
        "g",
        "h",
        "j",
        "k",
        "l",
        "semi",
        "apostrophe",
        "enter",
    ],
    [
        "left_shift",
        "z",
        "x",
        "c",
        "v",
        "b",
        "n",
        "m",
        "comma",
        "full_stop",
        "slash",
        "right_shift",
    ],
    [
        "left_ctrl",
        "super",
        "left_alt",
        "space",
        "right_alt",
        "fn",
        "right_ctrl",
        "left",
        "down",
        "up",
        "right",
    ],
]


def _header(*bytes7):
    b = list(bytes7[:7])
    return bytes(b + [(255 - sum(b)) & 0xFF])


class Tastatur:
    def __init__(self):
        import device

        if not device.keyboard():
            raise PermissionError("Unsupported keyboard")
        self.lib = ctypes.CDLL("libusb-1.0.so.0")
        self.ctx = ctypes.c_void_p()
        rc = self.lib.libusb_init(ctypes.byref(self.ctx))
        if rc != 0:
            raise RuntimeError(f"USB initialization failed: {rc}")
        self.handle = self._find()
        if not self.handle:
            self.lib.libusb_free_device_list(self._liste, 1)
            self.lib.libusb_exit(self.ctx)
            raise RuntimeError("Keyboard unavailable or access denied")
        rc = self.lib.libusb_set_auto_detach_kernel_driver(self.handle, 1)
        if rc == 0:
            rc = self.lib.libusb_claim_interface(self.handle, IFACE)
        if rc != 0:
            self._usb_schliessen()
            raise RuntimeError(f"Cannot open RGB interface: {rc}")

    def _find(self):
        class DD(ctypes.Structure):
            _fields_ = [
                ("bLength", ctypes.c_uint8),
                ("bDescriptorType", ctypes.c_uint8),
                ("bcdUSB", ctypes.c_uint16),
                ("bDeviceClass", ctypes.c_uint8),
                ("bDeviceSubClass", ctypes.c_uint8),
                ("bDeviceProtocol", ctypes.c_uint8),
                ("bMaxPacketSize0", ctypes.c_uint8),
                ("idVendor", ctypes.c_uint16),
                ("idProduct", ctypes.c_uint16),
                ("bcdDevice", ctypes.c_uint16),
                ("iManufacturer", ctypes.c_uint8),
                ("iProduct", ctypes.c_uint8),
                ("iSerialNumber", ctypes.c_uint8),
                ("bNumConfigurations", ctypes.c_uint8),
            ]

        self._liste = ctypes.POINTER(ctypes.c_void_p)()
        anz = self.lib.libusb_get_device_list(self.ctx, ctypes.byref(self._liste))
        for i in range(anz):
            d = DD()
            device = ctypes.c_void_p(self._liste[i])
            self.lib.libusb_get_device_descriptor(device, ctypes.byref(d))
            if d.idVendor == VID and d.idProduct == PID:
                h = ctypes.c_void_p()
                if self.lib.libusb_open(device, ctypes.byref(h)) == 0:
                    return h
        return None

    def _ctrl(self, daten):
        if len(daten) != 8:
            raise ValueError("Expected 8 bytes")
        buf = (ctypes.c_uint8 * 8)(*daten)
        rc = self.lib.libusb_control_transfer(
            self.handle, 0x21, 0x09, 0x0300, IFACE, buf, 8, 1000
        )
        if rc != len(daten):
            raise RuntimeError(f"RGB-control transfer failed: {rc}")
        return rc

    def _interrupt_out(self, daten):
        buf = (ctypes.c_uint8 * len(daten))(*daten)
        uebertragen = ctypes.c_int(0)
        rc = self.lib.libusb_interrupt_transfer(
            self.handle, EP_OUT, buf, len(daten), ctypes.byref(uebertragen), 1000
        )
        return rc, uebertragen.value

    def abschalten(self):
        self._ctrl(_header(0x08, 0x00, 0x01, 0x06, 0x00, 0x07, 0x01))

    def preset(self, programm, tempo=6, helligkeit=60, farbe=1):
        return self._ctrl(_header(0x08, 0x00, programm, tempo, helligkeit, farbe, 0x01))

    def zustand(self, modus=1, helligkeit=60, farbe=1, slot=0):
        return self._ctrl(
            _header(0x08, 0x00, 0x33 + slot, 0x00, helligkeit, farbe, 0x01)
        )

    def layout_hochladen(self, farben, slot=0, helligkeit=60):
        """Unspecified keys stay dark."""
        if not 0 <= slot <= 4:
            raise ValueError("slot must be 0..4")
        self._ctrl(_header(0x12, 0x00, slot, 0x08, 0x00, 0x00, 0x00))
        daten = bytearray()
        for block in range(8):
            for j in range(16):
                idx = block * 16 + j + 1
                r, g, b = farben.get(idx, (0, 0, 0))
                daten += bytes([idx, r & 0xFF, g & 0xFF, b & 0xFF])
        rc, n = self._interrupt_out(bytes(daten))
        if rc != 0 or n != 512:
            raise RuntimeError(f"Interrupt-Transfer failed: rc={rc}, {n} Byte")
        self.zustand(helligkeit=helligkeit, farbe=1, slot=slot)

    def schliessen(self):
        self.lib.libusb_release_interface(self.handle, IFACE)
        self._usb_schliessen()

    def _usb_schliessen(self):
        self.lib.libusb_close(self.handle)
        self.lib.libusb_free_device_list(self._liste, 1)
        self.lib.libusb_exit(self.ctx)
