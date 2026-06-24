#!/usr/bin/env python3
"""PastePlain — Strip formatting from clipboard, paste plain text."""

import rumps
import threading
import time
import AppKit
from AppKit import NSPasteboard, NSPasteboardTypeString
import os
import tempfile
from PIL import Image, ImageDraw
from Foundation import NSBlockOperation, NSOperationQueue


def main_thread(fn):
    op = NSBlockOperation.alloc().init()
    op.addExecutionBlock_(fn)
    NSOperationQueue.mainQueue().addOperation_(op)


def get_plain_text():
    """Get clipboard as plain text."""
    pb = NSPasteboard.generalPasteboard()
    return pb.stringForType_(NSPasteboardTypeString) or ""


def set_plain_text(text):
    """Set clipboard to plain text only (strip all formatting)."""
    pb = NSPasteboard.generalPasteboard()
    pb.clearContents()
    pb.setString_forType_(text, NSPasteboardTypeString)


def paste_now():
    """Simulate Cmd+V to paste."""
    import Quartz
    from Quartz import CGEventCreate, kCGEventKeyDown, kCGEventKeyUp
    from Quartz import CGEventPostToPid, kCGHIDEventTap
    
    src = Quartz.CGEventSourceCreate(0)
    
    # Cmd+V down
    ev_down = Quartz.CGEventCreateKeyboardEvent(src, 9, True)  # 9 = V
    Quartz.CGEventSetFlags(ev_down, 1 << 20)  # cmd flag
    Quartz.CGEventPost(0, ev_down)
    
    # Cmd+V up
    ev_up = Quartz.CGEventCreateKeyboardEvent(src, 9, False)
    Quartz.CGEventSetFlags(ev_up, 1 << 20)
    Quartz.CGEventPost(0, ev_up)


def create_icon():
    """Generate a simple 'TxT' icon."""
    size = 32
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # White square background
    draw.rounded_rectangle([2, 4, 30, 30], radius=4, fill=(200, 200, 220, 255),
                           outline=(100, 120, 200, 255), width=1)
    # "T" letter
    draw.rectangle([10, 8, 22, 10], fill=(60, 80, 180, 255))
    draw.rectangle([14, 10, 18, 24], fill=(60, 80, 180, 255))
    # "x" and "t" hint
    draw.rectangle([8, 18, 24, 20], fill=(100, 120, 220, 200))
    
    path = os.path.join(tempfile.gettempdir(), "pasteplain_icon.png")
    img.save(path, "PNG")
    return path


class PastePlain(rumps.App):
    def __init__(self):
        icon_path = create_icon()
        super().__init__("P", icon=icon_path, template=False)
        self.update_title()
        
        # Timer to refresh display
        self.timer = rumps.Timer(self.update_title, 2)
        self.timer.start()
    
    def update_title(self, _=None):
        """Show first few chars of clipboard in menu bar."""
        try:
            text = get_plain_text()
            if text:
                preview = text.strip().replace('\n', ' ')[:15]
                self.title = f"📋 {preview}"
            else:
                self.title = "📋 (empty)"
        except:
            self.title = "📋 PastePlain"
        
        # Refresh menu
        self._build_menu()
    
    def _build_menu(self):
        self.menu.clear()
        
        # Show current clipboard preview
        text = get_plain_text()
        preview = text.strip().replace('\n', ' ↵ ')[:60] if text else "(empty)"
        
        self.menu.add(rumps.MenuItem(f"📋 {preview}"))
        self.menu.add(rumps.separator)
        
        self.menu.add(rumps.MenuItem("✂️ 去格式 / Strip & Copy", callback=self.action_strip))
        self.menu.add(rumps.MenuItem("📄 去格式并粘贴 / Strip & Paste", callback=self.action_strip_paste))
        self.menu.add(rumps.separator)
        self.menu.add(rumps.MenuItem("🔄 刷新 / Refresh", callback=self.update_title))
        self.menu.add(rumps.MenuItem("❌ 退出 / Quit", callback=rumps.quit_application))
    
    def action_strip(self, _):
        """Strip formatting and copy to clipboard."""
        threading.Thread(target=self._do_strip, daemon=True).start()
    
    def _do_strip(self):
        text = get_plain_text()
        if not text.strip():
            main_thread(lambda: rumps.notification("PastePlain", "⚠️ 剪贴板为空", "请先复制内容"))
            return
        
        # Strip common formatting artifacts
        cleaned = self._clean_text(text)
        
        set_plain_text(cleaned)
        main_thread(lambda: self.update_title())
        main_thread(lambda: rumps.notification(
            "PastePlain", "✅ 已去格式", f"{len(cleaned)} chars → plain text"))
    
    def action_strip_paste(self, _):
        """Strip formatting, copy, then paste."""
        threading.Thread(target=self._do_strip_paste, daemon=True).start()
    
    def _do_strip_paste(self):
        text = get_plain_text()
        if not text.strip():
            main_thread(lambda: rumps.notification("PastePlain", "⚠️ 剪贴板为空", "请先复制内容"))
            return
        
        cleaned = self._clean_text(text)
        set_plain_text(cleaned)
        
        time.sleep(0.1)
        try:
            paste_now()
            main_thread(lambda: rumps.notification(
                "PastePlain", "✅ 已去格式并粘贴",
                f"{len(cleaned)} chars → stripped → pasted"))
        except Exception as e:
            main_thread(lambda: rumps.notification(
                "PastePlain", "⚠️ 粘贴失败", str(e)[:50]))
    
    def _clean_text(self, text):
        """Remove common rich text artifacts."""
        import re
        # Remove zero-width characters
        text = re.sub(r'[\u200b\u200c\u200d\u2060\ufeff]', '', text)
        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        # Remove non-breaking spaces
        text = text.replace('\u00a0', ' ')
        # Collapse multiple spaces (but keep newlines)
        lines = text.split('\n')
        lines = [re.sub(r'  +', ' ', l) for l in lines]
        text = '\n'.join(lines)
        return text.strip()


if __name__ == "__main__":
    app = PastePlain()
    app.run()
