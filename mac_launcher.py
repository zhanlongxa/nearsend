"""Keep the Finder/Dock reopen event active while Waitress runs."""
from AppKit import NSAlert, NSApplication, NSMenu, NSMenuItem, NSWorkspace
from Foundation import NSObject, NSURL


class AppDelegate(NSObject):
    def applicationDidFinishLaunching_(self, notification):
        self.openPage_(None)

    def applicationShouldHandleReopen_hasVisibleWindows_(self, app, visible):
        self.openPage_(None)
        return False

    def openPage_(self, sender):
        if not NSWorkspace.sharedWorkspace().openURL_(self.url):
            alert = NSAlert.alloc().init()
            alert.setMessageText_("无法打开网页，请检查默认浏览器设置。")
            alert.runModal()


def run_desktop(url):
    app = NSApplication.sharedApplication()
    delegate = AppDelegate.alloc().init()
    delegate.url = NSURL.URLWithString_(url)
    app.setDelegate_(delegate)
    menu = NSMenu.alloc().init()
    item = NSMenuItem.alloc().init()
    menu.addItem_(item)
    actions = NSMenu.alloc().init()
    item.setSubmenu_(actions)
    actions.addItemWithTitle_action_keyEquivalent_("打开网页", "openPage:", "o").setTarget_(delegate)
    actions.addItemWithTitle_action_keyEquivalent_("退出", "terminate:", "q")
    app.setMainMenu_(menu)
    app.run()
