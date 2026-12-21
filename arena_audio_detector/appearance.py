"""Shared desktop controls, drawn at the display's Tk scaling factor."""
from io import BytesIO
from tkinter import PhotoImage, ttk

from PIL import Image, ImageDraw

BG = "#F7F9FD"
INK = "#17243C"
MUTED = "#566783"
BLUE = "#315CEE"
BORDER = "#D8E0ED"
FONT = ("Microsoft YaHei UI", 10)
BOLD = (*FONT, "bold")
OVERLAY = dict(bg="#101B2D", alternate="#1B2941", fg="#F5F8FF", red="#FF808A", gold="#FFCE75", purple="#C9A1FF", blue="#75BFFF")


def artwork(name, size, color):
    scale = 8
    im = Image.new("RGBA", (24 * scale, 24 * scale))
    draw = ImageDraw.Draw(im)

    def points(*values):
        return tuple(round(v * scale) for v in values)

    def line(*coords, width=2):
        draw.line(points(*coords), fill=color, width=round(scale * width), joint="curve")

    if name == "wave":
        draw.rounded_rectangle(points(0, 0, 24, 24), radius=7*scale, fill=BLUE)
        for x, length in zip((5, 8.5, 12, 15.5, 19), (4, 10, 16, 8, 5)):
            draw.rounded_rectangle(points(x-1, 12-length/2, x+1, 12+length/2), scale, fill=color)
    elif name == "refresh":
        draw.arc(points(3, 3, 21, 21), 50, 350, fill=color, width=2*scale)
        line(20.5, 4, 20.5, 10.5, 14, 10.5)
    elif name == "keyboard":
        draw.rounded_rectangle(points(1, 4, 23, 20), 3*scale, outline=color, width=2*scale)
        for x in range(5, 21, 3):
            for y in (9, 12):
                draw.ellipse(points(x-.9, y-.9, x+.9, y+.9), fill=color)
        line(8, 16, 16, 16)
    elif name == "play":
        draw.polygon(points(6, 3, 21, 12, 6, 21), fill=color)
    elif name == "stop":
        draw.rounded_rectangle(points(4, 4, 20, 20), radius=3*scale, fill=color)
    elif name == "down":
        line(5, 9, 12, 16, 19, 9, width=2.5)
    elif name == "dot":
        draw.ellipse(points(3, 3, 21, 21), fill=color)
    elif name == "info":
        draw.ellipse(points(1, 1, 23, 23), fill="#E5ECFF")
        draw.ellipse(points(10.8, 6, 13.2, 8.4), fill=color)
        line(12, 10.5, 12, 17)
    return im.resize((size, size), Image.Resampling.LANCZOS)


class Appearance:
    def __init__(self, root):
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        self.images = []
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        root.configure(bg=BG)
        root.iconphoto(True, self.icon("wave", 32))
        root.option_add("*TCombobox*Listbox.font", FONT)
        root.option_add("*TCombobox*Listbox.selectBackground", BLUE)
        root.option_add("*TCombobox*Listbox.selectForeground", "white")
        root.option_add("*TCombobox*Listbox.foreground", INK)
        root.option_add("*TCombobox*Listbox.background", "white")

        self._button("Primary", BLUE, "#234CD2", "white", BLUE)
        self._button("Secondary", "white", "#EDF2FF", INK, BORDER)
        self.style.configure("Recording.Secondary.TButton", foreground=BLUE)
        self.style.configure("Warning.Secondary.TButton", foreground="#AB5011")
        self._button("Link", BG, "#E9EFFD", BLUE, BG)
        for name, fill, fg in (("Live", "#DCF6EB", "#00784D"),
                               ("Idle", "#E8EDF6", MUTED), ("Error", "#FDE7E9", "#AE2A40")):
            self._surface(name, fill, fill, 13)
            self.style.layout(name + ".TLabel", [(name + ".surface", {"sticky": "nswe", "children": [
                ("Label.padding", {"sticky": "nswe", "children": [("Label.label", {"sticky": "nswe"})]})]})])
            self.style.configure(name + ".TLabel", foreground=fg, font=(FONT[0], 9, "bold"),
                                 padding=(self.px(11), self.px(4)), background=BG)
        self._surface("Source", "white", BORDER, 10, focus=BLUE)
        self.style.element_create("Source.arrow", "image", self.icon("down", 17, MUTED))
        self.style.layout("Source.TCombobox", [
            ("Source.surface", {"sticky": "nswe", "children": [
                ("Combobox.padding", {"sticky": "nswe", "children": [
                    ("Source.arrow", {"side": "right", "sticky": "e"}),
                    ("Combobox.textarea", {"sticky": "nswe"})]})]})])
        self.style.configure("Source.TCombobox", padding=(self.px(13), self.px(10)), background=BG)
        self.style.map("Source.TCombobox", fieldbackground=[("readonly", "white")],
                       selectbackground=[("readonly", "white")], selectforeground=[("readonly", INK)],
                       foreground=[("readonly", INK)])

    def px(self, pixels):
        return round(pixels * self.scale)

    def _photo(self, image):
        data = BytesIO()
        image.save(data, format="PNG")
        photo = PhotoImage(master=self.root, data=data.getvalue())
        self.images.append(photo)
        return photo

    def icon(self, name, size, color="white"):
        return self._photo(artwork(name, self.px(size), color))

    def _surface(self, name, fill, border, radius, hover=None, focus=None):
        # Only the middle pixels stretch, keeping corners circular at every width.
        r = self.px(radius)
        size = r * 2 + 3

        def tile(bg, edge):
            image = Image.new("RGB", (size*4, size*4), BG)
            ImageDraw.Draw(image).rounded_rectangle((0, 0, size*4-1, size*4-1), 4*r,
                                                    fill=bg, outline=edge, width=4)
            return self._photo(image.resize((size, size), Image.Resampling.LANCZOS))

        states = []
        if hover:
            states.extend([("disabled", tile("#E4E9F2", "#E4E9F2")),
                           ("pressed", tile(hover, "#7894F8")), ("active", tile(hover, hover))])
        if focus:
            states.append(("focus", tile(fill, focus)))
        self.style.element_create(name + ".surface", "image", tile(fill, border), *states,
                                  border=r+1, padding=0, sticky="nswe")

    def _button(self, name, fill, hover, fg, border):
        self._surface(name, fill, border, 10, hover, "#9AABFF")
        style = name + ".TButton"
        self.style.layout(style, [(name + ".surface", {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
        self.style.configure(style, padding=(self.px(14), self.px(10)), anchor="center", width=0,
                             font=BOLD if name == "Primary" else FONT, foreground=fg, background=BG)
        self.style.map(style, foreground=[("disabled", "#74849B")])
