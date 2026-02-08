#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESP32 AES加解密上位机工具（无闪烁弹窗版）
"""
import hashlib
import base64
import tkinter as tk
from tkinter import ttk
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding

# 核心加解密函数（保持不变）
def sha256_digest(key: str) -> bytes:
    sha256 = hashlib.sha256()
    sha256.update(key.encode("utf-8"))
    return sha256.digest()

def pkcs7_pad(data: bytes, block_size: int = 16) -> bytes:
    padder = padding.PKCS7(block_size * 8).padder()
    return padder.update(data) + padder.finalize()

def pkcs7_unpad(data: bytes, block_size: int = 16) -> bytes:
    unpadder = padding.PKCS7(block_size * 8).unpadder()
    return unpadder.update(data) + unpadder.finalize()

def aes_256_cbc_encrypt(plain_text: str, key: str) -> str:
    if not plain_text:
        raise ValueError("明文不能为空！")
    if not key:
        raise ValueError("密钥不能为空！")
    
    aes_key = sha256_digest(key)
    plain_bytes = plain_text.encode("utf-8")
    padded_plain = pkcs7_pad(plain_bytes)
    
    DEFAULT_IV = b"\x00" * 16
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(DEFAULT_IV), backend=default_backend())
    encryptor = cipher.encryptor()
    cipher_bytes = encryptor.update(padded_plain) + encryptor.finalize()
    
    return base64.b64encode(cipher_bytes).decode("utf-8")

def aes_256_cbc_decrypt(cipher_text: str, key: str) -> str:
    if not cipher_text:
        raise ValueError("密文不能为空！")
    if not key:
        raise ValueError("密钥不能为空！")
    
    aes_key = sha256_digest(key)
    try:
        cipher_bytes = base64.b64decode(cipher_text)
    except base64.binascii.Error:
        raise ValueError("密文格式错误，不是有效的Base64编码！")
    
    DEFAULT_IV = b"\x00" * 16
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(DEFAULT_IV), backend=default_backend())
    decryptor = cipher.decryptor()
    padded_plain = decryptor.update(cipher_bytes) + decryptor.finalize()
    
    try:
        plain_bytes = pkcs7_unpad(padded_plain)
        return plain_bytes.decode("utf-8")
    except ValueError:
        raise ValueError("解密失败！可能是密钥错误或密文被篡改。")

# GUI界面（彻底解决弹窗闪烁）
class AES_GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ESP32 AES-256-CBC加解密工具")
        self.root.geometry("800x600")
        
        # 工具窗口强制居中+刷新
        self.center_window()
        self.root.update_idletasks()
        
        self.style = ttk.Style()
        self.style.configure("TLabel", font=("微软雅黑", 10))
        self.style.configure("TButton", font=("微软雅黑", 10), width=10)
        self.style.configure("TEntry", font=("微软雅黑", 10))
        
        # 公共密钥区域
        self.key_label = ttk.Label(root, text="加解密密钥：")
        self.key_label.grid(row=0, column=0, padx=10, pady=20, sticky="w")
        
        self.key_var = tk.StringVar(value="a1adfef9ed014286b7f7a314ee978f15")
        self.key_entry = ttk.Entry(root, textvariable=self.key_var, width=60)
        self.key_entry.grid(row=0, column=1, padx=10, pady=20, sticky="we")
        
        self.show_key_btn = ttk.Button(root, text="显示密钥", command=self.toggle_key_visibility)
        self.show_key_btn.grid(row=0, column=2, padx=10, pady=20)
        self.key_visible = False
        
        # 加密功能区域
        self.plain_label = ttk.Label(root, text="待加密明文：")
        self.plain_label.grid(row=1, column=0, padx=10, pady=5, sticky="nw")
        
        self.plain_text = tk.Text(root, width=60, height=6, wrap=tk.WORD, font=("微软雅黑", 10))
        self.plain_text.grid(row=1, column=1, padx=10, pady=5, sticky="we")
        self.plain_text.insert(tk.END, "123456")
        
        self.encrypt_btn = ttk.Button(root, text="执行加密", command=self.encrypt_action)
        self.encrypt_btn.grid(row=2, column=1, padx=10, pady=10, sticky="w")
        
        self.cipher_label = ttk.Label(root, text="加密结果：")
        self.cipher_label.grid(row=3, column=0, padx=10, pady=5, sticky="w")
        
        self.cipher_var = tk.StringVar()
        self.cipher_entry = ttk.Entry(root, textvariable=self.cipher_var, width=60, state="readonly")
        self.cipher_entry.grid(row=3, column=1, padx=10, pady=5, sticky="we")
        
        self.copy_cipher_btn = ttk.Button(root, text="复制密文", command=self.copy_cipher)
        self.copy_cipher_btn.grid(row=3, column=2, padx=10, pady=5)
        
        # 解密功能区域
        self.decrypt_cipher_label = ttk.Label(root, text="待解密密文：")
        self.decrypt_cipher_label.grid(row=4, column=0, padx=10, pady=5, sticky="nw")
        
        self.decrypt_cipher_text = tk.Text(root, width=60, height=6, wrap=tk.WORD, font=("微软雅黑", 10))
        self.decrypt_cipher_text.grid(row=4, column=1, padx=10, pady=5, sticky="we")
        
        self.decrypt_btn = ttk.Button(root, text="执行解密", command=self.decrypt_action)
        self.decrypt_btn.grid(row=5, column=1, padx=10, pady=10, sticky="w")
        
        self.decrypt_plain_label = ttk.Label(root, text="解密结果：")
        self.decrypt_plain_label.grid(row=6, column=0, padx=10, pady=5, sticky="w")
        
        self.decrypt_plain_var = tk.StringVar()
        self.decrypt_plain_entry = ttk.Entry(root, textvariable=self.decrypt_plain_var, width=60, state="readonly")
        self.decrypt_plain_entry.grid(row=6, column=1, padx=10, pady=5, sticky="we")
        
        self.copy_plain_btn = ttk.Button(root, text="复制明文", command=self.copy_plain)
        self.copy_plain_btn.grid(row=6, column=2, padx=10, pady=5)
        
        # 通用功能按钮
        self.clear_btn = ttk.Button(root, text="清空所有内容", command=self.clear_all)
        self.clear_btn.grid(row=7, column=1, padx=10, pady=20)
        
        root.grid_columnconfigure(1, weight=1)

    # 工具窗口居中
    def center_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = 800
        window_height = 600
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")

    # 【核心修复】弹窗创建时先隐藏，计算好坐标后再显示，无闪烁
    def show_center_message(self, title, message):
        # 1. 先计算好弹窗的居中坐标（创建弹窗前就计算，避免闪烁）
        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_w = self.root.winfo_width()
        root_h = self.root.winfo_height()
        
        # 预估弹窗尺寸（避免创建后再计算）
        msg_width = 240  # 固定弹窗宽度
        msg_height = 120 # 固定弹窗高度
        x = root_x + (root_w - msg_width) // 2
        y = root_y + (root_h - msg_height) // 2
        
        # 2. 创建弹窗时直接指定居中坐标，且先隐藏
        top = tk.Toplevel(self.root)
        top.title(title)
        top.transient(self.root)
        top.resizable(False, False)
        top.geometry(f"{msg_width}x{msg_height}+{x}+{y}")  # 直接设置最终位置
        top.withdraw()  # 先隐藏，避免渲染到默认位置
        
        # 3. 添加弹窗内容
        msg = tk.Message(top, text=message, font=("微软雅黑", 10), width=200)
        msg.pack(padx=20, pady=20)
        btn = ttk.Button(top, text="确定", command=top.destroy)
        btn.pack(pady=5)
        
        # 4. 刷新后再显示，无任何闪烁
        top.update_idletasks()
        top.deiconify()  # 显示弹窗
        
        # 5. 模态弹窗
        top.focus_set()
        top.grab_set()

    def toggle_key_visibility(self):
        if self.key_visible:
            self.key_entry.config(show="")
            self.show_key_btn.config(text="显示密钥")
            self.key_visible = False
        else:
            self.key_entry.config(show="●")
            self.show_key_btn.config(text="隐藏密钥")
            self.key_visible = True

    def encrypt_action(self):
        try:
            key = self.key_var.get().strip()
            plain_text = self.plain_text.get(1.0, tk.END).strip()
            cipher_text = aes_256_cbc_encrypt(plain_text, key)
            
            self.cipher_var.set(cipher_text)
            self.decrypt_cipher_text.delete(1.0, tk.END)
            self.decrypt_cipher_text.insert(tk.END, cipher_text)
            
            self.show_center_message("成功", "加密完成！")
        except Exception as e:
            self.show_center_message("错误", f"加密失败：{str(e)}")

    def decrypt_action(self):
        try:
            key = self.key_var.get().strip()
            cipher_text = self.decrypt_cipher_text.get(1.0, tk.END).strip()
            plain_text = aes_256_cbc_decrypt(cipher_text, key)
            
            self.decrypt_plain_var.set(plain_text)
            self.show_center_message("成功", "解密完成！")
        except Exception as e:
            self.show_center_message("错误", f"解密失败：{str(e)}")

    def copy_cipher(self):
        cipher_text = self.cipher_var.get()
        if not cipher_text:
            self.show_center_message("提示", "暂无加密结果可复制！")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(cipher_text)
        self.show_center_message("成功", "密文已复制到剪贴板！")

    def copy_plain(self):
        plain_text = self.decrypt_plain_var.get()
        if not plain_text:
            self.show_center_message("提示", "暂无解密结果可复制！")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(plain_text)
        self.show_center_message("成功", "明文已复制到剪贴板！")

    def clear_all(self):
        self.key_var.set("")
        self.plain_text.delete(1.0, tk.END)
        self.cipher_var.set("")
        self.decrypt_cipher_text.delete(1.0, tk.END)
        self.decrypt_plain_var.set("")
        self.show_center_message("提示", "所有内容已清空！")

# 程序入口
if __name__ == "__main__":
    try:
        from cryptography.hazmat.primitives import padding
    except ImportError:
        import os
        os.system("pip install cryptography -i https://pypi.tuna.tsinghua.edu.cn/simple")
        root_temp = tk.Tk()
        root_temp.withdraw()
        tk.messagebox.showinfo("提示", "已自动安装依赖库，请重启工具！")
        root_temp.destroy()
    else:
        root = tk.Tk()
        app = AES_GUI(root)
        root.mainloop()
