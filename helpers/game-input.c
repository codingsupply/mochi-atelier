// Fixed gaming controls only. No input grabbing, raw event stream or saved data.
#include <fcntl.h>
#include <glob.h>
#include <string.h>
#include <linux/input.h>
#include <poll.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <grp.h>

static const unsigned keys[] = {
    KEY_W, KEY_A, KEY_S, KEY_D, KEY_LEFTSHIFT, KEY_LEFTALT,
    KEY_SPACE, KEY_LEFTCTRL, KEY_R, KEY_Z, KEY_E, KEY_Q,
    KEY_TAB, KEY_F, KEY_I, KEY_P, KEY_M, KEY_J,
    KEY_T, KEY_ESC, KEY_F5, KEY_F9, KEY_1, KEY_2,
    KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8,
    KEY_C, KEY_CAPSLOCK, KEY_SLASH
};
static const unsigned buttons[] = { BTN_LEFT, BTN_RIGHT };

static uint64_t state(int fd, const unsigned *codes, size_t count) {
    unsigned char bits[(KEY_CNT+7)/8] = {0};
    if (fd < 0 || ioctl(fd, EVIOCGKEY(sizeof bits), bits) < 0) return 0;
    uint64_t result = 0;
    for (size_t i=0; i<count; i++) {
        unsigned key = codes[i];
        if (bits[key/8] & (1u << (key%8))) result |= UINT64_C(1) << i;
    }
    return result;
}

int main(void) {
    glob_t paths = {0};
    if (glob("/dev/input/by-id/usb-GIGABYTE_USB-HID_Keyboard_*-event-kbd", 0, NULL, &paths)) return 2;
    int keyboard = -1;
    for (size_t i=0; i<paths.gl_pathc; i++) {
        if (strstr(paths.gl_pathv[i], "-if")) continue;
        if (keyboard >= 0) return 2;
        keyboard = open(paths.gl_pathv[i], O_RDONLY|O_CLOEXEC);
    }
    globfree(&paths);
    int mouse = open("/dev/input/by-id/usb-Razer_Razer_DeathAdder_Essential-event-mouse", O_RDONLY|O_CLOEXEC);
    if (keyboard < 0) return 2;
    // Give up privileges immediately after opening the two devices.
    if (geteuid()==0 && (setgroups(0,NULL) || setgid(65534) || setuid(65534))) return 3;
    if (prctl(PR_SET_DUMPABLE,0)) return 4;
    struct pollfd control = {STDIN_FILENO, POLLIN, 0};
    uint64_t previous = UINT64_MAX;
    while (poll(&control,1,8)==0) {
        uint64_t value = state(keyboard, keys, sizeof keys / sizeof keys[0]);
        const unsigned slots[] = {KEY_KP1, KEY_KP2, KEY_KP3, KEY_KP4, KEY_KP5, KEY_KP6, KEY_KP7, KEY_KP8};
        value |= state(keyboard, slots, 8) << 22;
        value |= state(mouse, buttons, 2) << 33;
        if (mouse >= 0) value |= UINT64_C(1) << 63;
        if (value != previous) {
            uint64_t mask = value;
            if (write(STDOUT_FILENO,&mask,sizeof mask)!=sizeof mask) break;
            previous=value;
        }
    }
    return 0;
}
