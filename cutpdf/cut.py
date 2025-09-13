import tkinter as tk
from tkinter import filedialog, messagebox
from PyPDF2 import PdfReader, PdfWriter
import os
from typing import List, Set

def parse_ranges(text: str, max_page: int) -> List[int]:
    """
    解析形如 '1,3-5,7' 的字符串为 0-based 页码列表（已去重、排序）。
    max_page 为总页数（1-based 上限）。
    """
    pages: Set[int] = set()
    text = text.strip()
    if not text:
        return []
    parts = [p.strip() for p in text.split(",") if p.strip()]
    for part in parts:
        if "-" in part:
            a, b = part.split("-", 1)
            if not a.isdigit() or not b.isdigit():
                raise ValueError(f"无效区间: {part}")
            start = int(a)
            end = int(b)
            if start > end:
                start, end = end, start
            if start < 1 or end > max_page:
                raise ValueError(f"区间越界: {part}（1~{max_page}）")
            for i in range(start, end + 1):
                pages.add(i - 1)  # 转 0-based
        else:
            if not part.isdigit():
                raise ValueError(f"无效页码: {part}")
            i = int(part)
            if i < 1 or i > max_page:
                raise ValueError(f"页码越界: {i}（1~{max_page}）")
            pages.add(i - 1)
    return sorted(pages)

class PDFCutterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Cut (选择页面导出)")
        self.reader = None
        self.pdf_path = None

        # 顶部：打开文件 & 信息
        top = tk.Frame(root, padx=10, pady=8)
        top.pack(fill="x")
        tk.Button(top, text="打开 PDF…", command=self.open_pdf).pack(side="left")
        self.info_var = tk.StringVar(value="未打开文件")
        tk.Label(top, textvariable=self.info_var, anchor="w").pack(side="left", padx=10)

        # 中部：列表 + 输入
        mid = tk.Frame(root, padx=10, pady=8)
        mid.pack(fill="both", expand=True)

        # 左侧：页码列表
        left = tk.Frame(mid)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="页面（多选：Shift/Command）").pack(anchor="w")
        self.listbox = tk.Listbox(left, selectmode="extended", exportselection=False)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar = tk.Scrollbar(left, command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=scrollbar.set)

        # 右侧：操作区
        right = tk.Frame(mid, padx=10)
        right.pack(side="left", fill="y")
        tk.Button(right, text="全选", command=self.select_all).pack(fill="x", pady=2)
        tk.Button(right, text="反选", command=self.invert_select).pack(fill="x", pady=2)
        tk.Button(right, text="清空选择", command=self.clear_select).pack(fill="x", pady=2)

        tk.Label(right, text="或输入页码/区间：\n例如 1,3-5,7").pack(anchor="w", pady=(8,2))
        self.range_entry = tk.Entry(right, width=22)
        self.range_entry.pack(fill="x")
        tk.Button(right, text="应用选择", command=self.apply_from_entry).pack(fill="x", pady=(4,10))

        self.status_var = tk.StringVar(value="")
        tk.Label(right, textvariable=self.status_var, fg="gray").pack(anchor="w")

        # 底部：导出按钮
        bottom = tk.Frame(root, padx=10, pady=8)
        bottom.pack(fill="x")
        tk.Button(bottom, text="导出所选页面…", command=self.export_selected).pack(side="left")
        tk.Button(bottom, text="退出", command=root.quit).pack(side="right")

    def open_pdf(self):
        path = filedialog.askopenfilename(
            title="选择 PDF 文件",
            filetypes=[("PDF files", "*.pdf")],
        )
        if not path:
            return
        try:
            reader = PdfReader(path)
            # 部分加密/权限受限文件需先处理
            if reader.is_encrypted:
                try:
                    reader.decrypt("")  # 尝试空密码
                except Exception:
                    messagebox.showerror("错误", "该 PDF 被加密，无法读取。")
                    return
            self.reader = reader
            self.pdf_path = path
            self.populate_pages()
            fname = os.path.basename(path)
            self.info_var.set(f"{fname}  |  共 {len(reader.pages)} 页")
            self.status_var.set("已加载 PDF")
        except Exception as e:
            messagebox.showerror("错误", f"打开失败：{e}")

    def populate_pages(self):
        self.listbox.delete(0, tk.END)
        if not self.reader:
            return
        n = len(self.reader.pages)
        for i in range(n):
            self.listbox.insert(tk.END, f"第 {i+1} 页")
        self.clear_select()

    def select_all(self):
        self.listbox.select_set(0, tk.END)
        self.status_var.set(f"已选择 {len(self.get_selected_indices())} 页")

    def invert_select(self):
        n = self.listbox.size()
        current = set(self.get_selected_indices())
        self.listbox.select_clear(0, tk.END)
        for i in range(n):
            if i not in current:
                self.listbox.select_set(i)
        self.status_var.set(f"已选择 {len(self.get_selected_indices())} 页")

    def clear_select(self):
        self.listbox.select_clear(0, tk.END)
        self.status_var.set("已清空选择")

    def get_selected_indices(self) -> List[int]:
        return list(self.listbox.curselection())

    def apply_from_entry(self):
        if not self.reader:
            messagebox.showwarning("提示", "请先打开一个 PDF。")
            return
        rng = self.range_entry.get()
        try:
            indices = parse_ranges(rng, len(self.reader.pages))
        except ValueError as ve:
            messagebox.showerror("输入错误", str(ve))
            return
        self.listbox.select_clear(0, tk.END)
        for i in indices:
            self.listbox.select_set(i)
            self.listbox.see(i)
        self.status_var.set(f"已应用输入，选择 {len(indices)} 页")

    def export_selected(self):
        if not self.reader:
            messagebox.showwarning("提示", "请先打开一个 PDF。")
            return
        indices = self.get_selected_indices()
        if not indices:
            messagebox.showwarning("提示", "尚未选择页面。可在列表多选或在输入框填入区间。")
            return
        # 保存路径
        default_name = "extracted.pdf"
        if self.pdf_path:
            base, _ = os.path.splitext(os.path.basename(self.pdf_path))
            default_name = f"{base}_extracted.pdf"
        save_path = filedialog.asksaveasfilename(
            title="保存为…",
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF files", "*.pdf")],
        )
        if not save_path:
            return
        try:
            writer = PdfWriter()
            for i in indices:
                writer.add_page(self.reader.pages[i])
            with open(save_path, "wb") as f:
                writer.write(f)
            messagebox.showinfo("完成", f"已导出 {len(indices)} 页至：\n{save_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{e}")

def main():
    root = tk.Tk()
    app = PDFCutterApp(root)
    root.minsize(560, 380)
    root.mainloop()

if __name__ == "__main__":
    main()