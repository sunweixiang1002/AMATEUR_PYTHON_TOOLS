#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MessagePack <=> JSON 双向转换工具（按钮文字简化版）
"""
import tkinter as tk
from tkinter import ttk, messagebox
import msgpack
import json
import binascii

# 核心转换函数（保持不变）
def msgpack_to_json(msgpack_data: str) -> str:
    try:
        clean_data = ''.join([c for c in msgpack_data if c in '0123456789abcdefABCDEF'])
        if not clean_data:
            raise ValueError("输入的MessagePack数据为空")
        binary_data = binascii.unhexlify(clean_data)
        unpacked_data = msgpack.unpackb(binary_data, raw=False, strict_map_key=False)
        json_data = json.dumps(unpacked_data, ensure_ascii=False, indent=4, sort_keys=False)
        return json_data
    except binascii.Error:
        raise ValueError("无效的十六进制格式！请检查输入的MessagePack数据")
    except msgpack.UnpackException:
        raise ValueError("MessagePack解码失败！数据格式错误")
    except Exception as e:
        raise ValueError(f"转换失败：{str(e)}")

def json_to_msgpack(json_data: str) -> str:
    try:
        parsed_data = json.loads(json_data)
        packed_data = msgpack.packb(parsed_data, use_bin_type=True)
        hex_data = binascii.hexlify(packed_data).decode('utf-8').upper()
        formatted_hex = ' '.join([hex_data[i:i+2] for i in range(0, len(hex_data), 2)])
        return formatted_hex
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON格式错误：{str(e)}")
    except Exception as e:
        raise ValueError(f"转换失败：{str(e)}")

# GUI界面（按钮文字简化）
class MsgPackJsonConverter:
    def __init__(self, root):
        self.root = root
        self.root.title("MessagePack <=> JSON 双向转换工具")
        self.root.geometry("920x720")  # 适配简化后的按钮
        self.root.resizable(True, True)
        
        # 居中窗口
        self.center_window()
        
        # 样式配置
        self.style = ttk.Style()
        self.style.configure("TLabel", font=("微软雅黑", 10))
        self.style.configure("TButton", font=("微软雅黑", 10), width=10)  # 按钮宽度适配简化文字
        self.style.configure("TNotebook", font=("微软雅黑", 10))
        
        # 主框架
        main_frame = ttk.Frame(root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ========== 输入区域 ==========
        input_label = ttk.Label(main_frame, text="输入数据：", font=("微软雅黑", 11, "bold"))
        input_label.grid(row=0, column=0, sticky="w", pady=(0,5))
        
        self.input_text = tk.Text(main_frame, width=45, height=15, wrap=tk.WORD,
                                  font=("Consolas", 10), bg="#f8f8f8", relief=tk.SUNKEN)
        input_scroll = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.input_text.yview)
        self.input_text.configure(yscrollcommand=input_scroll.set)
        self.input_text.grid(row=1, column=0, sticky="nsew", padx=(0,15))
        input_scroll.grid(row=1, column=1, sticky="ns")
        
        # ========== 输出区域 ==========
        output_label = ttk.Label(main_frame, text="转换结果：", font=("微软雅黑", 11, "bold"))
        output_label.grid(row=0, column=2, sticky="w", pady=(0,5))
        
        self.output_text = tk.Text(main_frame, width=45, height=15, wrap=tk.WORD,
                                   font=("Consolas", 10), bg="#f0f8ff", relief=tk.SUNKEN, state=tk.DISABLED)
        output_scroll = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.output_text.yview)
        self.output_text.configure(yscrollcommand=output_scroll.set)
        self.output_text.grid(row=1, column=2, sticky="nsew")
        output_scroll.grid(row=1, column=3, sticky="ns")
        
        # ========== 控制按钮区域（等距布局） ==========
        ctrl_frame = ttk.Frame(main_frame)
        ctrl_frame.grid(row=2, column=0, columnspan=4, pady=10, sticky="ew")
        
        # 转换类型选择
        self.convert_type = tk.StringVar(value="msgpack_to_json")
        ttk.Radiobutton(ctrl_frame, text="MessagePack → JSON", variable=self.convert_type,
                        value="msgpack_to_json").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(ctrl_frame, text="JSON → MessagePack", variable=self.convert_type,
                        value="json_to_msgpack").pack(side=tk.LEFT, padx=10)
        
        # 功能按钮组（等距排列）
        btn_group = ttk.Frame(ctrl_frame)
        btn_group.pack(side=tk.RIGHT)
        
        ttk.Button(btn_group, text="执行转换", command=self.on_convert).pack(side=tk.LEFT, padx=8)
        ttk.Button(btn_group, text="清空输入", command=self.clear_input).pack(side=tk.LEFT, padx=8)
        ttk.Button(btn_group, text="清空输出", command=self.clear_output).pack(side=tk.LEFT, padx=8)
        # 关键：按钮文字简化为“复制结果”
        ttk.Button(btn_group, text="复制结果", command=self.copy_output).pack(side=tk.LEFT, padx=8)
        
        # 列/行权重配置
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(2, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)

    def center_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = 920
        window_height = 720
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")

    # 其他方法（保持不变）
    def on_convert(self):
        try:
            input_data = self.input_text.get(1.0, tk.END).strip()
            if not input_data:
                messagebox.showwarning("提示", "输入数据不能为空！", parent=self.root)
                return
            if self.convert_type.get() == "msgpack_to_json":
                result = msgpack_to_json(input_data)
            else:
                result = json_to_msgpack(input_data)
            self.clear_output()
            self.output_text.config(state=tk.NORMAL)
            self.output_text.insert(tk.END, result)
            self.output_text.config(state=tk.DISABLED)
            messagebox.showinfo("成功", "转换完成！", parent=self.root)
        except ValueError as e:
            messagebox.showerror("错误", str(e), parent=self.root)
        except Exception as e:
            messagebox.showerror("错误", f"未知错误：{str(e)}", parent=self.root)

    def clear_input(self):
        self.input_text.delete(1.0, tk.END)

    def clear_output(self):
        self.output_text.config(state=tk.NORMAL)
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state=tk.DISABLED)

    def copy_output(self):
        output_data = self.output_text.get(1.0, tk.END).strip()
        if not output_data:
            messagebox.showwarning("提示", "暂无转换结果可复制！", parent=self.root)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(output_data)
        messagebox.showinfo("成功", "结果已复制到剪贴板！", parent=self.root)

# 程序入口
if __name__ == "__main__":
    try:
        import msgpack
    except ImportError:
        import os
        os.system("pip install msgpack -i https://pypi.tuna.tsinghua.edu.cn/simple")
        messagebox.showinfo("提示", "已自动安装msgpack依赖，请重启工具！")
    else:
        root = tk.Tk()
        app = MsgPackJsonConverter(root)
        root.mainloop()
