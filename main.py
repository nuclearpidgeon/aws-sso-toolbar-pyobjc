from pathlib import Path
from datetime import datetime, timedelta, timezone
import json
import logging

import objc
from Foundation import (
    NSObject, NSLog, TRUE, NSAttributedString, NSDictionary, NSTimer
)
from AppKit import (
    NSApplication, NSStatusBar, NSStatusItem, NSVariableStatusItemLength,
    NSApplicationActivationPolicyProhibited,
    NSMenu, NSMenuItem,
    NSColor,
    NSForegroundColorAttributeName
)
from PyObjCTools import AppHelper


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('aws-sso-toolbar.main')


NSApplicationDelegate = objc.protocolNamed('NSApplicationDelegate')


def plural(n):
    return n, abs(n) != 1 and "s" or ""
def timedelta_str(td, show_seconds=False):
    # adapted from python stdlib (cpython Lib/_pydatetime.py)

    # divmod will round down to -1 in <1 quotient cases for negative numbers
    # (which usually leads to "-1 days" in small timedelta values).
    # Get a total seconds amount to check for negativity, then use absolute
    # val for calculating time components.
    total_seconds = td.total_seconds()
    if total_seconds < 0:
        is_negative = True
        total_seconds = abs(total_seconds)
    else:
        is_negative = False
    mm, ss = divmod(total_seconds, 60)
    hh, mm = divmod(mm, 60)
    dd, hh = divmod(hh, 24)
    s = "%dh %02dm" % (hh, mm)
    if show_seconds:
        s += " %02ds" % (ss,)
    if dd:
        s = ("%d day%s, " % plural(dd)) + s
    if is_negative:
        s += " ago"
    return s

def get_current_token_state():
    found_token = None
    token_cachedir_p = Path.home().joinpath('.aws', 'sso', 'cache')
    if not token_cachedir_p.exists():
        logger.warning("no token cache dir found at %s", token_cachedir_p)
        return None
    for maybe_token_p in token_cachedir_p.iterdir():
        if maybe_token_p.suffix == '.json':
            with open(maybe_token_p, 'r') as maybe_token_f:
                try:
                    maybe_token_json = json.load(maybe_token_f)
                except:
                    logger.exception("couldn't parse JSON from %s", maybe_token_p)
                    continue
                else:
                    if 'accessToken' in maybe_token_json and 'expiresAt' in maybe_token_json:
                        expiry_date = datetime.fromisoformat(maybe_token_json['expiresAt'])
                        return maybe_token_p, maybe_token_json, expiry_date
                    else:
                        logger.warning("skipping file %s as it doesn't have expected fields", maybe_token_p)
                        continue
    if not found_token:
        return None

class AppDelegate(NSObject):
    __pyobjc_protocols__ = [NSApplicationDelegate]
    def applicationDidFinishLaunching_(self, sender):
        NSLog(f"{__name__}: App booted")

        try:
            self.current_token_state = get_current_token_state()
        except:
            logger.exception("token loading failed")
        else:
            logger.info("found SSO token at %s", self.current_token_state[0])

        sysbar = NSStatusBar.systemStatusBar()
        # must retain statusbar as instance var to prevent it leaking
        # into the released reference ether
        # see https://stackoverflow.com/questions/141432
        self.statusbar = sysbar.statusItemWithLength_(NSVariableStatusItemLength)

        self.menu = NSMenu()
        self.statusbar.setMenu_(self.menu)
        self.menuBtnQuit = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Quit",
            objc.selector(self.quitHandler_, signature=b'v@:@'),
            ""
        )
        self.menuBtnQuit.setTarget_(self)
        self.menu.addItem_(self.menuBtnQuit)

        if self.current_token_state is not None:
            now = datetime.now(tz=timezone.utc)
            logger.debug("\nnow=%r\ntoken=%r", now, self.current_token_state[2])
            expiry_td = self.current_token_state[2] - now
            self.setStatusbarTimestr_(expiry_td)
            # work out remaining # of secs til next update
            _mm, ss = divmod(expiry_td.seconds, 60)
            logger.info("starting bootstrap timer with %ss callback", ss)
            self.timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                ss + 1,
                self,
                objc.selector(
                    self.bootstrapTimerCallback,
                    signature=b'v@:'
                ),
                None,
                False
            )
        else:
            self.statusbar.setTitle_("-- no token --")
        self.statusbar.setEnabled_(TRUE)

    def quitHandler_(self, sender):
        logger.info("quit requested")
        # sys.exit() actually just straight up doesn't work in PyObjC -
        # apparently this is the canonical way to quit an app
        NSApplication.sharedApplication().terminate_(sender)

    def bootstrapTimerCallback(self):
        logger.info("bootstrap timer callback")
        # Update, then start a proper recurring timer now that things should be
        # at least somewhat synchronised with the update rate
        self.updateTimestr()
        # big shoutout to https://lethain.com/how-to-use-selectors-in-pyobjc/ for this
        s = objc.selector(
            self.updateTimestr,
            # v = void
            # @: = instance method
            signature=b'v@:'
        )
        self.timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            60.0,
            self,
            s,
            None,
            True
        )

    def updateTimestr(self):
        now = datetime.now(tz=timezone.utc)
        # logger.debug("\nnow=%r\ntoken=%r", now, self.current_token_state[2])
        expiry_td = self.current_token_state[2] - now
        self.setStatusbarTimestr_(expiry_td)

    def setStatusbarTimestr_(self, td):
        if td > timedelta(0):
            self.statusbar.setTitle_(timedelta_str(td))
        else:
            attributed_titlestr = NSAttributedString.alloc().initWithString_attributes_(
                timedelta_str(td),
                NSDictionary.dictionaryWithObject_forKey_(
                    NSColor.redColor(),
                    NSForegroundColorAttributeName
                )
            )
            self.statusbar.setAttributedTitle_(attributed_titlestr)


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