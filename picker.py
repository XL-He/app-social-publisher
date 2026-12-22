import json, sys, tkinter as tk
from tkinter import filedialog
from engine import FORMATS

kind=sys.argv[1]
window=tk.Tk()
window.withdraw()
window.attributes('-topmost',True)
paths=filedialog.askopenfilenames(parent=window,title='选择本机素材',
    filetypes=[('可用素材',' '.join('*'+s for s in sorted(FORMATS[kind])))],multiple=kind=='note') if kind=='note' else (
    filedialog.askopenfilename(parent=window,title='选择本机文件',filetypes=[('可用素材',' '.join('*'+s for s in sorted(FORMATS[kind])))]),)
print(json.dumps([x for x in paths if x]))
window.destroy()
