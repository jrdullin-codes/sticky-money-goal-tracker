"""Money Tracker v2: dashboard, goal screen and records."""
import json, os, shutil
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, simpledialog

try:  # optional, for goal pictures
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    Image = None
try:  # sharper text on Windows
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (AttributeError, OSError):
    pass

DATA = os.path.join(os.path.expanduser("~"), "money_tracker_new.json")
DARK = dict(bg="#151617", card="#1f2022", text="#f2f2f2", muted="#9a9a9a", track="#36373a")
GOLD, RED, GREEN = "#e3b84e", "#e0282f", "#28b446"


def make_goal(name, target, saved=0):
    records = [[str(date.today()), saved, "Starting balance"]] if saved else []
    return dict(name=name, target=target, records=records, due="2027-12-31", image="")


def load():
    try:
        with open(DATA, encoding="utf-8") as f:
            items = json.load(f)
    except FileNotFoundError:
        return []  # start with no goals
    except (OSError, ValueError):
        shutil.copy(DATA, DATA + ".bad")
        return []
    if any("records" not in g for g in items):  # upgrade any old-format goals
        shutil.copy(DATA, DATA + ".mixed.bak")
        items = [g if "records" in g else make_goal(g["name"], g["target"], g.get("saved", 0))
                 for g in items]
    return items


def save():
    with open(DATA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(goals, f, indent=2)
    os.replace(DATA + ".tmp", DATA)


def saved(g):
    return round(sum(r[1] for r in g["records"]), 2)


def money(x):
    return f"₱{x:,.2f}".removesuffix(".00")


def ask(title, prompt, start=""):
    return simpledialog.askstring(title, prompt, initialvalue=start, parent=window)


def ask_number(title, prompt, start=""):
    text = ask(title, prompt, start)
    if text is None:
        return None
    try:
        value = round(float(text.replace(",", "").replace("₱", "")), 2)
        if abs(value) < 1e12:
            return value
    except ValueError:
        pass
    messagebox.showerror(title, "Please type a number, like 102.49", parent=window)


# ---- drawing helpers (sizes are scaled for your screen) ----
def S(*values):
    return [v * scale for v in values]


def label(x, y, text, size=10, color=None, anchor="center", bold=False, tag=""):
    canvas.create_text(*S(x, y), text=text, anchor=anchor, fill=color or theme["text"], tags=tag,
                       font=("Segoe UI", size, "bold" if bold else "normal"))


def box(x1, y1, x2, y2, color, tag=""):
    canvas.create_rectangle(*S(x1, y1, x2, y2), fill=color, outline="", tags=tag)


def button(x1, y1, x2, y2, text, action, color=None, fill=None):
    tag = f"b{x1}-{y1}"
    box(x1, y1, x2, y2, fill or theme["card"], tag)
    label((x1 + x2) / 2, (y1 + y2) / 2, text, 11, color, bold=True, tag=tag)
    on_click(tag, action)


def on_click(tag, action):
    canvas.tag_bind(tag, "<Button-1>", lambda e: window.after_idle(action))


def picture(g, x, y, size, tag=""):
    px = int(size * scale)
    key = (g["image"], px)
    if Image and g["image"] and key not in pictures:
        try:
            img = Image.open(g["image"]).convert("RGBA")
            side = min(img.size)
            left, top = (img.width - side) // 2, (img.height - side) // 2
            img = img.crop((left, top, left + side, top + side)).resize((px, px))
            mask = Image.new("L", (px, px), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, px, px), fill=255)
            img.putalpha(mask)
            pictures[key] = ImageTk.PhotoImage(img)
        except OSError:
            pass
    if key in pictures:
        canvas.create_image(*S(x, y), image=pictures[key], tags=tag)
    else:
        canvas.create_oval(*S(x - size / 2, y - size / 2, x + size / 2, y + size / 2),
                           fill="#000000", outline="", tags=tag)
        label(x, y, g["name"][:1].upper(), int(size / 3), GOLD, bold=True, tag=tag)


# ---- screens ----
def go(goal=None, tab="GOAL"):
    global current, view
    current, view = goal, tab
    canvas.yview_moveto(0)
    draw()


def dashboard(w):
    button(6, 4, 66, 30, "+ Goal", new_goal, fill=theme["bg"])
    for x, text, value, action in ((w - 168, "Mini", mini, toggle_mini), (w - 100, "Pin on top", on_top, toggle_top)):
        tag = f"c{text[0]}"
        label(x, 17, ("☑ " if value else "☐ ") + text, 9, anchor="w", tag=tag)
        on_click(tag, action)
    y = 38
    for i, g in enumerate(goals):
        tag, total = f"g{i}", saved(g)
        ratio = max(0, min(total / g["target"], 1))
        color = GREEN if ratio >= 1 else RED
        height = 30 if mini else 70
        box(8, y, w - 8, y + height, theme["card"], tag)
        label(18, y + 13, g["name"], 10, anchor="w", bold=True, tag=tag)
        label(w - 18, y + 13, f"{int(ratio * 100)}%", 10, color, "e", True, tag)
        bar_y, thick = y + (23 if mini else 29), 3 if mini else 9
        box(18, bar_y, w - 18, bar_y + thick, theme["track"], tag)
        if ratio:
            box(18, bar_y, 18 + (w - 36) * ratio, bar_y + thick, color, tag)
        if not mini:
            left = money(max(g["target"] - total, 0))
            label(18, y + 54, f"{money(total)} of {money(g['target'])}  •  {left} left", 9,
                  theme["muted"], "w", tag=tag)
        on_click(tag, lambda g=g: go(g))
        # right-click moves a goal up
        canvas.tag_bind(tag, "<Button-3>", lambda e, i=i: window.after_idle(lambda: move_up(i)))
        y += height + 6


def goal_screen(w):
    g, total = current, saved(current)
    ratio = max(0, min(total / g["target"], 1))
    button(6, 10, 44, 42, "←", go, GOLD, theme["bg"])
    label(w / 2, 26, g["name"], 12, GOLD, bold=True)
    button(w - 44, 10, w - 6, 42, "✎", edit_menu, GOLD, theme["bg"])
    for i, tab in enumerate(("GOAL", "RECORDS")):
        button(i * w / 2, 48, (i + 1) * w / 2, 76, tab, lambda t=tab: go(g, t),
               theme["text"] if view == tab else theme["muted"], theme["bg"])
    box(0 if view == "GOAL" else w / 2, 76, w / 2 if view == "GOAL" else w, 78, GOLD)
    if view == "RECORDS":
        y = 90
        for i in range(len(g["records"]) - 1, -1, -1):
            day, amount, note = g["records"][i]
            tag = f"r{i}"
            box(8, y, w - 8, y + 46, theme["card"], tag)
            label(18, y + 14, note, anchor="w", tag=tag)
            label(18, y + 33, day, 8, theme["muted"], "w", tag=tag)
            label(w - 18, y + 23, money(amount), 11, GREEN if amount > 0 else RED, "e", tag=tag)
            canvas.tag_bind(tag, "<Button-3>", lambda e, i=i: delete_record(i))
            y += 52
        label(w / 2, y + 14, "Right-click a record to delete it", 8, theme["muted"])
        return
    mid, left = w / 2, max(g["target"] - total, 0)
    color = GREEN if ratio >= 1 else RED
    if g["image"]:
        picture(g, 40, 110, 46)
    label(mid, 100, money(total), 18)
    label(mid, 126, f"of {money(g['target'])}  •  {int(ratio * 100)}%", 9, theme["muted"])
    box(18, 146, w - 18, 155, theme["track"])
    if ratio:
        box(18, 146, 18 + (w - 36) * ratio, 155, color)
    label(mid, 174, f"{money(left)} left", 10)
    button(18, 190, w - 18, 222, "+  Add saving", add_saving, GOLD)
    days = (date.fromisoformat(g["due"]) - date.today()).days
    note = f"{days} days to go" if days > 0 else "date reached"
    label(mid, 240, f"Target {date.fromisoformat(g['due']):%d %b %Y}  •  {note}", 9, GOLD)
    if days > 0:
        for x, title, span in ((w * .18, "Daily", 1), (mid, "Weekly", 7), (w * .82, "Monthly", 30.44)):
            label(x, 262, title, 8, theme["muted"])
            label(x, 280, money(round(left / max(days / span, 1), 2)), 10)


def draw(event=None):
    canvas.delete("all")
    canvas.configure(bg=theme["bg"])
    w = canvas.winfo_width() / scale
    (goal_screen if current else dashboard)(w)
    bottom = canvas.bbox("all")[3] + 10 * scale
    canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), max(bottom, canvas.winfo_height())))


# ---- actions ----
def toggle_top():
    global on_top
    on_top = not on_top
    window.attributes("-topmost", on_top)
    draw()


def toggle_mini():
    global mini, full_size
    mini = not mini
    if mini:
        full_size = window.geometry()
        window.geometry(f"{window.winfo_width()}x{int((48 + 36 * len(goals)) * scale)}")
    else:
        window.geometry(full_size)
    draw()


def move_up(i):
    if i:
        goals[i - 1], goals[i] = goals[i], goals[i - 1]
        save()
        draw()


def new_goal():
    name = ask("New goal", "Goal name:")
    target = ask_number("New goal", "Target amount:") if name else None
    if target and target > 0:
        goals.append(make_goal(name, target))
        save()
        draw()


def add_saving():
    amount = ask_number("Add saving", "Amount (use - to subtract):")
    if amount:
        note = ask("Add saving", "Note (optional):") or "Saving"
        current["records"].append([str(date.today()), amount, note])
        save()
        draw()


def delete_record(i):
    if messagebox.askyesno("Delete", "Delete this record?", parent=window):
        del current["records"][i]
        save()
        draw()


def edit(field):
    g = current
    if field == "name":
        value = ask("Edit", "Goal name:", g["name"])
    elif field == "target":
        value = ask_number("Edit", "Target amount:", g["target"])
        value = value if value and value > 0 else None
    elif field == "due":
        value = ask("Edit", "Target date (YYYY-MM-DD):", g["due"])
        try:
            value = str(date.fromisoformat(value)) if value else None
        except ValueError:
            messagebox.showerror("Edit", "Use this format: 2027-12-31", parent=window)
            return
    else:
        if not Image:
            messagebox.showinfo("Picture", "Install Pillow first to use pictures.", parent=window)
            return
        value = filedialog.askopenfilename(filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp")])
    if value:
        g[field] = value
        save()
        draw()


def delete_goal():
    if messagebox.askyesno("Delete", f"Delete {current['name']}?", parent=window):
        goals.remove(current)
        save()
        go()


def edit_menu():
    menu = tk.Menu(window, tearoff=False)
    for text, field in (("Name", "name"), ("Target amount", "target"), ("Target date", "due"),
                        ("Picture", "image")):
        menu.add_command(label=text, command=lambda f=field: edit(f))
    menu.add_separator()
    menu.add_command(label="Delete goal", command=delete_goal)
    menu.tk_popup(window.winfo_pointerx(), window.winfo_pointery())


window = tk.Tk()
window.title("Money Tracker")
scale = window.winfo_fpixels("1i") / 96
window.geometry(f"{int(350 * scale)}x{int(360 * scale)}")
window.minsize(int(320 * scale), int(90 * scale))
theme, current, view, pictures = DARK, None, "GOAL", {}
goals = load()
save()

on_top, mini, full_size = False, False, ""
canvas = tk.Canvas(window, highlightthickness=0)
canvas.pack(fill="both", expand=True)
canvas.bind("<Configure>", draw)
canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-e.delta // 120, "units"))
window.mainloop()