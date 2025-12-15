from pathlib import Path

import objc
from Foundation import NSObject, NSLog, TRUE
from AppKit import NSApplication, NSStatusBar, NSStatusItem, NSVariableStatusItemLength, NSApplicationActivationPolicyProhibited
from PyObjCTools import AppHelper

NSApplicationDelegate = objc.protocolNamed('NSApplicationDelegate')

class AppDelegate(NSObject):
    __pyobjc_protocols__ = [NSApplicationDelegate]
    def applicationDidFinishLaunching_(self, sender):
        NSLog(f"{__name__}: App booted")
        sysbar = NSStatusBar.systemStatusBar()
        # must retain statusbar as instance var to prevent it leaking
        # into the released reference ether
        # see https://stackoverflow.com/questions/141432
        self.statusbar = sysbar.statusItemWithLength_(NSVariableStatusItemLength)
        self.statusbar.setTitle_("Python Test")
        self.statusbar.setEnabled_(TRUE)

if __name__ == "__main__":
    app = NSApplication.sharedApplication()
    # disable dock icon
    app.setActivationPolicy_(NSApplicationActivationPolicyProhibited)
    delegate = AppDelegate.alloc().init()
    app.setDelegate_(delegate)
    AppHelper.runEventLoop(installInterrupt=True)

    # sysbar = NSStatusBar.systemStatusBar()
    # mbar = sysbar.statusItemWithLength_(NSVariableStatusItemLength)
    # mbar.setTitle_("Python Main Test")
    # mbar.setEnabled_(TRUE)
    # mbar.retain()
    # AppHelper.runConsoleEventLoop()