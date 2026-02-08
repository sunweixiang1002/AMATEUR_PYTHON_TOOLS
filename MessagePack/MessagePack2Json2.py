import json
import msgpack
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from tkinter import font
import threading
import traceback
from pathlib import Path
import sys
import os
import binascii
import struct
from datetime import datetime

class MessagePackJSONConverterGUI:
    """MessagePack与JSON双向转换工具的GUI界面"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("MessagePack ↔ JSON 双向转换工具")
        self.root.geometry("900x700")
        
        # 设置图标
        try:
            self.root.iconbitmap(default=self.get_icon_path())
        except:
            pass
        
        # 设置主题样式
        self.setup_styles()
        
        # 创建界面
        self.create_widgets()
        
        # 当前转换方向
        self.current_mode = "msgpack_to_json"  # 默认从MessagePack转JSON
        
        # 存储二进制数据
        self.binary_data = None
        
    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        
        # 使用clam主题
        style.theme_use('clam')
        
        # 自定义颜色
        self.bg_color = "#f0f0f0"
        self.button_color = "#4CAF50"
        self.button_hover = "#45a049"
        self.clear_button = "#f44336"
        self.clear_hover = "#d32f2f"
        self.copy_button = "#2196F3"
        self.copy_hover = "#1976D2"
        
        # 配置主窗口背景
        self.root.configure(bg=self.bg_color)
        
        # 配置按钮样式
        style.configure('Action.TButton', 
                       padding=10, 
                       font=('Segoe UI', 10, 'bold'),
                       borderwidth=1,
                       relief="flat")
        
        style.map('Action.TButton',
                 background=[('active', self.button_hover), ('!disabled', self.button_color)],
                 foreground=[('!disabled', 'white')])
        
        style.configure('Clear.TButton', 
                       padding=10, 
                       font=('Segoe UI', 10, 'bold'),
                       borderwidth=1,
                       relief="flat")
        
        style.map('Clear.TButton',
                 background=[('active', self.clear_hover), ('!disabled', self.clear_button)],
                 foreground=[('!disabled', 'white')])
        
        style.configure('Copy.TButton', 
                       padding=10, 
                       font=('Segoe UI', 10, 'bold'),
                       borderwidth=1,
                       relief="flat")
        
        style.map('Copy.TButton',
                 background=[('active', self.copy_hover), ('!disabled', self.copy_button)],
                 foreground=[('!disabled', 'white')])
        
        # 单选按钮样式
        style.configure('Custom.TRadiobutton',
                       background=self.bg_color,
                       font=('Segoe UI', 11))
    
    def get_icon_path(self):
        """获取图标路径"""
        # 如果是打包的exe文件
        if hasattr(sys, '_MEIPASS'):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        
        # 尝试查找图标文件
        icon_path = os.path.join(base_path, "icon.ico")
        if os.path.exists(icon_path):
            return icon_path
        
        # 如果没有图标文件，使用默认
        return None
    
    def create_widgets(self):
        """创建界面控件"""
        
        # 创建标题
        title_frame = tk.Frame(self.root, bg=self.bg_color)
        title_frame.pack(pady=20)
        
        title_label = tk.Label(
            title_frame,
            text="MessagePack ↔ JSON 双向转换工具",
            font=('Segoe UI', 20, 'bold'),
            bg=self.bg_color,
            fg="#333"
        )
        title_label.pack()
        
        # 创建转换方向选择
        direction_frame = tk.LabelFrame(
            self.root,
            text="选择转换方向",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#555",
            padx=20,
            pady=10
        )
        direction_frame.pack(fill="x", padx=20, pady=10)
        
        # 转换方向单选按钮
        self.conversion_mode = tk.StringVar(value="msgpack_to_json")
        
        msgpack_to_json_radio = ttk.Radiobutton(
            direction_frame,
            text="MessagePack → JSON",
            variable=self.conversion_mode,
            value="msgpack_to_json",
            command=self.on_mode_change,
            style='Custom.TRadiobutton'
        )
        msgpack_to_json_radio.pack(side="left", padx=20, pady=5)
        
        json_to_msgpack_radio = ttk.Radiobutton(
            direction_frame,
            text="JSON → MessagePack",
            variable=self.conversion_mode,
            value="json_to_msgpack",
            command=self.on_mode_change,
            style='Custom.TRadiobutton'
        )
        json_to_msgpack_radio.pack(side="left", padx=20, pady=5)
        
        # 创建输入区域
        input_frame = tk.LabelFrame(
            self.root,
            text="输入数据",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#555",
            padx=10,
            pady=10
        )
        input_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # 输入文本框
        self.input_text = scrolledtext.ScrolledText(
            input_frame,
            height=8,
            font=('Consolas', 10),
            wrap=tk.WORD,
            bg='white',
            fg='black',
            insertbackground='black',
            relief=tk.SOLID,
            borderwidth=1
        )
        self.input_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 输入按钮框架
        input_buttons_frame = tk.Frame(input_frame, bg=self.bg_color)
        input_buttons_frame.pack(fill="x", pady=5)
        
        # 文件选择按钮
        ttk.Button(
            input_buttons_frame,
            text="📁 选择文件",
            command=self.load_file,
            style='Action.TButton'
        ).pack(side="left", padx=5)
        
        # 粘贴按钮
        ttk.Button(
            input_buttons_frame,
            text="📋 粘贴",
            command=self.paste_from_clipboard,
            style='Action.TButton'
        ).pack(side="left", padx=5)
        
        # 清空输入按钮
        ttk.Button(
            input_buttons_frame,
            text="🗑️ 清空输入",
            command=self.clear_input,
            style='Clear.TButton'
        ).pack(side="left", padx=5)
        
        # 输入文件标签
        self.input_file_label = tk.Label(
            input_buttons_frame,
            text="未选择文件",
            font=('Segoe UI', 9),
            bg=self.bg_color,
            fg="#666"
        )
        self.input_file_label.pack(side="left", padx=20)
        
        # 创建输出区域
        output_frame = tk.LabelFrame(
            self.root,
            text="转换结果",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#555",
            padx=10,
            pady=10
        )
        output_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # 输出文本框
        self.output_text = scrolledtext.ScrolledText(
            output_frame,
            height=8,
            font=('Consolas', 10),
            wrap=tk.WORD,
            bg='#f8f8f8',
            fg='black',
            insertbackground='black',
            relief=tk.SOLID,
            borderwidth=1,
            state='disabled'
        )
        self.output_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 输出按钮框架
        output_buttons_frame = tk.Frame(output_frame, bg=self.bg_color)
        output_buttons_frame.pack(fill="x", pady=5)
        
        # 执行转换按钮
        self.convert_button = ttk.Button(
            output_buttons_frame,
            text="🔄 执行转换",
            command=self.perform_conversion,
            style='Action.TButton'
        )
        self.convert_button.pack(side="left", padx=5)
        
        # 清空输出按钮
        ttk.Button(
            output_buttons_frame,
            text="🗑️ 清空输出",
            command=self.clear_output,
            style='Clear.TButton'
        ).pack(side="left", padx=5)
        
        # 复制结果按钮
        ttk.Button(
            output_buttons_frame,
            text="📋 复制结果",
            command=self.copy_output,
            style='Copy.TButton'
        ).pack(side="left", padx=5)
        
        # 保存文件按钮
        ttk.Button(
            output_buttons_frame,
            text="💾 保存文件",
            command=self.save_file,
            style='Action.TButton'
        ).pack(side="left", padx=5)
        
        # 状态栏
        self.status_bar = tk.Label(
            self.root,
            text="就绪",
            bd=1,
            relief=tk.SUNKEN,
            anchor=tk.W,
            bg='#e0e0e0',
            fg='#333',
            font=('Segoe UI', 9)
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 设置默认示例文本
        self.set_example_text()
    
    def set_example_text(self):
        """设置示例文本"""
        example_json = '''{
    "name": "示例数据",
    "version": 1.0,
    "items": ["item1", "item2", "item3"],
    "metadata": {
        "created": "2024-01-01",
        "author": "转换工具"
    }
}'''
        
        self.input_text.delete(1.0, tk.END)
        self.input_text.insert(1.0, example_json)
        
        # 更新状态
        self.input_file_label.config(text="示例JSON数据")
        self.update_status("已加载示例JSON数据")
    
    def paste_from_clipboard(self):
        """从剪贴板粘贴"""
        try:
            clipboard_content = self.root.clipboard_get()
            if clipboard_content:
                self.input_text.delete(1.0, tk.END)
                self.input_text.insert(1.0, clipboard_content)
                self.input_file_label.config(text="来自剪贴板")
                self.update_status("已粘贴剪贴板内容")
        except Exception as e:
            self.update_status("剪贴板为空或内容不可用")
    
    def on_mode_change(self):
        """转换方向改变时的处理"""
        new_mode = self.conversion_mode.get()
        
        if new_mode != self.current_mode:
            self.current_mode = new_mode
            
            # 清空输入输出
            self.clear_input()
            self.clear_output()
            
            # 根据新模式设置示例文本
            if new_mode == "msgpack_to_json":
                example_msgpack_hex = "83a46e616d65a8e7a4bae4be8be695b0e68daea776657273696f6f6ecb3ff0000000000000a56974656d7393a56974656d31a56974656d32a56974656d31a86d6574616461746182a763726561746564ac323032342d30312d3031a6617574686f72a8e8bdace68da2e5b7a5e585b7"
                self.input_text.delete(1.0, tk.END)
                self.input_text.insert(1.0, example_msgpack_hex)
                self.input_file_label.config(text="示例MessagePack数据（十六进制）")
                self.update_status("已切换到MessagePack → JSON模式")
            else:
                # 对于JSON转MessagePack，默认不显示示例
                example_json = '''{
    "name": "示例数据",
    "version": 1.0,
    "items": ["item1", "item2", "item3"],
    "metadata": {
        "created": "2024-01-01",
        "author": "转换工具"
    }
}'''
                self.input_text.delete(1.0, tk.END)
                self.input_text.insert(1.0, example_json)
                self.input_file_label.config(text="示例JSON数据")
                self.update_status("已切换到JSON → MessagePack模式")
    
    def load_file(self):
        """加载文件"""
        mode = self.conversion_mode.get()
        
        if mode == "msgpack_to_json":
            # 选择MessagePack文件
            filetypes = [
                ("MessagePack文件", "*.msgpack *.mp *.bin"),
                ("所有文件", "*.*")
            ]
        else:
            # 选择JSON文件
            filetypes = [
                ("JSON文件", "*.json *.txt"),
                ("所有文件", "*.*")
            ]
        
        filename = filedialog.askopenfilename(
            title="选择文件",
            filetypes=filetypes
        )
        
        if filename:
            try:
                file_size = os.path.getsize(filename)
                
                if mode == "msgpack_to_json":
                    # 读取二进制MessagePack文件
                    with open(filename, 'rb') as f:
                        content = f.read()
                    
                    # 显示十六进制格式
                    hex_str = binascii.hexlify(content).decode('ascii')
                    self.input_text.delete(1.0, tk.END)
                    self.input_text.insert(1.0, hex_str)
                    
                    # 保存原始二进制数据
                    self.binary_data = content
                    
                else:
                    # 读取JSON文件
                    with open(filename, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    self.input_text.delete(1.0, tk.END)
                    self.input_text.insert(1.0, content)
                
                # 保存文件路径供后续使用
                self.current_file = filename
                self.input_file_label.config(text=f"{os.path.basename(filename)} ({file_size} 字节)")
                self.update_status(f"已加载文件: {os.path.basename(filename)}")
                
            except Exception as e:
                messagebox.showerror("错误", f"加载文件失败:\n{str(e)}")
                self.update_status("文件加载失败")
    
    def perform_conversion(self):
        """执行转换"""
        # 在新线程中执行转换，避免界面卡顿
        thread = threading.Thread(target=self._perform_conversion_thread)
        thread.daemon = True
        thread.start()
    
    def _perform_conversion_thread(self):
        """转换线程"""
        try:
            # 禁用转换按钮
            self.root.after(0, lambda: self.convert_button.config(state='disabled'))
            
            # 更新状态
            self.root.after(0, self.update_status, "正在转换...")
            
            mode = self.conversion_mode.get()
            input_content = self.input_text.get(1.0, tk.END).strip()
            
            if mode == "msgpack_to_json":
                # MessagePack转JSON
                result = self.convert_msgpack_to_json(input_content)
            else:
                # JSON转MessagePack
                result = self.convert_json_to_msgpack(input_content)
            
            # 在主线程中更新UI
            self.root.after(0, self.display_result, result)
            self.root.after(0, self.update_status, "转换完成")
            
        except Exception as e:
            error_msg = f"转换失败:\n{str(e)}"
            self.root.after(0, lambda: self.show_error_dialog(error_msg))
            self.root.after(0, self.update_status, f"转换失败: {str(e)}")
        finally:
            # 重新启用转换按钮
            self.root.after(0, lambda: self.convert_button.config(state='normal'))
    
    def convert_msgpack_to_json(self, input_content):
        """MessagePack转JSON"""
        try:
            # 清理输入内容
            input_content = input_content.strip()
            
            # 如果没有输入内容，但有二进制数据，使用二进制数据
            if not input_content and hasattr(self, 'binary_data') and self.binary_data:
                msgpack_data = self.binary_data
            else:
                # 清理十六进制字符串
                hex_str = input_content.replace(' ', '').replace('\n', '').replace('\r', '').replace('\t', '')
                
                # 移除可能的0x前缀
                if hex_str.startswith('0x'):
                    hex_str = hex_str[2:]
                
                # 检查是否为有效的十六进制字符串
                if not all(c in '0123456789abcdefABCDEF' for c in hex_str):
                    raise ValueError("输入不是有效的十六进制字符串")
                
                # 检查长度是否为偶数
                if len(hex_str) % 2 != 0:
                    raise ValueError("十六进制字符串长度必须为偶数")
                
                try:
                    # 转换十六进制字符串为二进制
                    msgpack_data = binascii.unhexlify(hex_str)
                except binascii.Error as e:
                    raise ValueError(f"十六进制解码失败: {str(e)}")
            
            if not msgpack_data:
                raise ValueError("没有有效的MessagePack数据")
            
            # 尝试解码MessagePack
            try:
                # 使用unpackb进行解码
                decoded = msgpack.unpackb(msgpack_data, raw=False, strict_map_key=False)
                
                # 检查是否有额外数据
                if len(msgpack_data) > 0:
                    try:
                        # 尝试解码剩余数据，如果失败说明有额外数据
                        msgpack.unpackb(msgpack_data, raw=False, strict_map_key=False)
                    except:
                        pass  # 忽略额外数据的错误
                
            except msgpack.exceptions.ExtraData as e:
                # 处理额外数据的情况
                decoded = e.unpacked
                extra_data = e.extra
                extra_info = f"\n\n警告: 检测到 {len(extra_data)} 字节额外数据"
            except Exception as e:
                raise ValueError(f"MessagePack解码失败: {str(e)}")
            
            # 格式化为美观的JSON
            json_str = json.dumps(
                decoded,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
                default=str
            )
            
            # 如果有额外数据，添加到结果中
            if 'extra_info' in locals():
                json_str += extra_info
            
            # 添加原始数据信息
            info = f"原始数据信息:\n"
            info += f"• 数据大小: {len(msgpack_data)} 字节\n"
            info += f"• 十六进制长度: {len(binascii.hexlify(msgpack_data).decode('ascii'))} 字符\n"
            info += f"• 解码时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            info += "转换结果:\n"
            info += "-" * 40 + "\n"
            
            return info + json_str
            
        except Exception as e:
            # 显示详细的错误信息
            error_detail = traceback.format_exc()
            raise ValueError(f"MessagePack解码失败:\n{str(e)}\n\n详细错误:\n{error_detail}")
    
    def convert_json_to_msgpack(self, input_content):
        """JSON转MessagePack"""
        try:
            # 如果没有输入内容，使用示例数据
            if not input_content.strip():
                input_content = '{"message": "请输入JSON数据"}'
            
            # 解析JSON
            try:
                json_data = json.loads(input_content)
            except json.JSONDecodeError as e:
                # 尝试修复常见的JSON格式问题
                try:
                    # 移除额外的逗号
                    import re
                    fixed_json = re.sub(r',\s*}', '}', input_content)
                    fixed_json = re.sub(r',\s*]', ']', fixed_json)
                    json_data = json.loads(fixed_json)
                except:
                    raise ValueError(f"JSON解析失败: {str(e)}")
            
            # 编码为MessagePack
            try:
                msgpack_bytes = msgpack.packb(json_data, use_bin_type=True)
            except Exception as e:
                raise ValueError(f"MessagePack编码失败: {str(e)}")
            
            # 转换为可显示的格式（十六进制字符串）
            hex_str = binascii.hexlify(msgpack_bytes).decode('ascii')
            
            # 格式化十六进制字符串，每32个字符换行
            formatted_hex = ''
            for i in range(0, len(hex_str), 32):
                formatted_hex += hex_str[i:i+32] + '\n'
            
            # 保存二进制数据供保存文件使用
            self.msgpack_binary = msgpack_bytes
            
            # 生成结果信息
            result = f"转换信息:\n"
            result += f"• 原始JSON大小: {len(input_content)} 字符\n"
            result += f"• MessagePack大小: {len(msgpack_bytes)} 字节\n"
            result += f"• 压缩率: {(1 - len(msgpack_bytes) / len(input_content)) * 100:.1f}%\n"
            result += f"• 转换时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            result += f"十六进制表示:\n"
            result += "-" * 40 + "\n"
            result += formatted_hex + "\n"
            
            result += f"\nBase64编码:\n"
            result += "-" * 40 + "\n"
            result += binascii.b2a_base64(msgpack_bytes).decode('ascii').strip()
            
            return result
            
        except Exception as e:
            # 显示详细的错误信息
            error_detail = traceback.format_exc()
            raise ValueError(f"转换失败:\n{str(e)}\n\n详细错误:\n{error_detail}")
    
    def show_error_dialog(self, error_message):
        """显示错误对话框"""
        # 创建错误对话框窗口
        error_dialog = tk.Toplevel(self.root)
        error_dialog.title("转换失败")
        error_dialog.geometry("600x400")
        error_dialog.configure(bg=self.bg_color)
        error_dialog.resizable(True, True)
        
        # 使对话框模态
        error_dialog.transient(self.root)
        error_dialog.grab_set()
        
        # 错误标题
        title_label = tk.Label(
            error_dialog,
            text="转换失败",
            font=('Segoe UI', 14, 'bold'),
            bg=self.bg_color,
            fg="#d32f2f"
        )
        title_label.pack(pady=10)
        
        # 错误信息文本框
        error_text = scrolledtext.ScrolledText(
            error_dialog,
            height=15,
            font=('Consolas', 9),
            wrap=tk.WORD,
            bg='white',
            fg='black',
            relief=tk.SOLID,
            borderwidth=1
        )
        error_text.pack(fill="both", expand=True, padx=10, pady=10)
        error_text.insert(1.0, error_message)
        error_text.config(state='disabled')
        
        # 按钮框架
        button_frame = tk.Frame(error_dialog, bg=self.bg_color)
        button_frame.pack(pady=10)
        
        # 确定按钮
        ttk.Button(
            button_frame,
            text="确定",
            command=error_dialog.destroy,
            style='Action.TButton',
            width=10
        ).pack(side="left", padx=10)
        
        # 复制错误按钮
        ttk.Button(
            button_frame,
            text="复制错误",
            command=lambda: self.copy_to_clipboard(error_message),
            style='Copy.TButton',
            width=10
        ).pack(side="left", padx=10)
        
        # 居中显示
        error_dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (error_dialog.winfo_width() // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (error_dialog.winfo_height() // 2)
        error_dialog.geometry(f"+{x}+{y}")
    
    def copy_to_clipboard(self, text):
        """复制文本到剪贴板"""
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.update_status("错误信息已复制到剪贴板")
    
    def display_result(self, result):
        """显示转换结果"""
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.insert(1.0, result)
        self.output_text.config(state='disabled')
    
    def clear_input(self):
        """清空输入"""
        self.input_text.delete(1.0, tk.END)
        self.input_file_label.config(text="未选择文件")
        
        # 清除文件相关属性
        if hasattr(self, 'current_file'):
            delattr(self, 'current_file')
        if hasattr(self, 'binary_data'):
            self.binary_data = None
        
        self.update_status("已清空输入")
    
    def clear_output(self):
        """清空输出"""
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state='disabled')
        
        # 清除二进制数据
        if hasattr(self, 'msgpack_binary'):
            delattr(self, 'msgpack_binary')
        
        self.update_status("已清空输出")
    
    def copy_output(self):
        """复制输出结果到剪贴板"""
        try:
            output_content = self.output_text.get(1.0, tk.END).strip()
            if output_content:
                self.root.clipboard_clear()
                self.root.clipboard_append(output_content)
                self.update_status("结果已复制到剪贴板")
                messagebox.showinfo("成功", "转换结果已复制到剪贴板！")
            else:
                messagebox.showwarning("警告", "没有内容可复制！")
        except Exception as e:
            messagebox.showerror("错误", f"复制失败:\n{str(e)}")
    
    def save_file(self):
        """保存文件"""
        if not self.output_text.get(1.0, tk.END).strip():
            messagebox.showwarning("警告", "没有内容可保存！")
            return
        
        mode = self.conversion_mode.get()
        
        if mode == "msgpack_to_json":
            # 保存JSON文件
            filetypes = [
                ("JSON文件", "*.json"),
                ("文本文件", "*.txt"),
                ("所有文件", "*.*")
            ]
            default_ext = ".json"
        else:
            # 保存MessagePack文件
            filetypes = [
                ("MessagePack文件", "*.msgpack *.mp"),
                ("二进制文件", "*.bin"),
                ("所有文件", "*.*")
            ]
            default_ext = ".msgpack"
        
        filename = filedialog.asksaveasfilename(
            title="保存文件",
            defaultextension=default_ext,
            filetypes=filetypes
        )
        
        if filename:
            try:
                if mode == "msgpack_to_json":
                    # 保存JSON文件
                    output_content = self.output_text.get(1.0, tk.END)
                    
                    # 提取实际的JSON部分（去掉前面的信息文本）
                    lines = output_content.split('\n')
                    json_start = None
                    for i, line in enumerate(lines):
                        if line.strip() == '转换结果:':
                            json_start = i + 2  # 跳过分隔线
                            break
                    
                    if json_start is not None and json_start < len(lines):
                        json_content = '\n'.join(lines[json_start:])
                    else:
                        json_content = output_content
                    
                    with open(filename, 'w', encoding='utf-8') as f:
                        f.write(json_content)
                else:
                    # 保存MessagePack文件
                    if hasattr(self, 'msgpack_binary') and self.msgpack_binary:
                        with open(filename, 'wb') as f:
                            f.write(self.msgpack_binary)
                    else:
                        # 从输出文本提取十六进制数据
                        output_text = self.output_text.get(1.0, tk.END)
                        import re
                        
                        # 查找十六进制字符串（移除换行和空格）
                        hex_str = ''
                        for line in output_text.split('\n'):
                            if line.strip() and not line.startswith('•') and not line.startswith('十六进制'):
                                # 移除可能的非十六进制字符
                                clean_line = re.sub(r'[^0-9a-fA-F]', '', line)
                                hex_str += clean_line
                        
                        if hex_str:
                            binary_data = binascii.unhexlify(hex_str)
                            with open(filename, 'wb') as f:
                                f.write(binary_data)
                        else:
                            raise ValueError("无法从输出中提取MessagePack数据")
                
                self.update_status(f"文件已保存: {os.path.basename(filename)}")
                messagebox.showinfo("成功", f"文件已保存到:\n{filename}")
                
            except Exception as e:
                messagebox.showerror("错误", f"保存文件失败:\n{str(e)}")
    
    def update_status(self, message):
        """更新状态栏"""
        self.status_bar.config(text=f"状态: {message}")
    
    def on_closing(self):
        """关闭窗口时的处理"""
        if messagebox.askokcancel("退出", "确定要退出程序吗？"):
            self.root.destroy()

def main():
    """主函数"""
    try:
        # 检查依赖
        import msgpack
        import tkinter
        
        # 创建主窗口
        root = tk.Tk()
        
        # 设置窗口图标（如果有的话）
        try:
            root.iconbitmap(default='icon.ico')
        except:
            pass
        
        # 创建应用
        app = MessagePackJSONConverterGUI(root)
        
        # 设置关闭事件
        root.protocol("WM_DELETE_WINDOW", app.on_closing)
        
        # 运行主循环
        root.mainloop()
        
    except ImportError as e:
        print(f"错误: 缺少依赖库: {e}")
        print("请安装所需依赖:")
        print("pip install msgpack")
        input("按回车键退出...")
    except Exception as e:
        print(f"程序启动失败: {e}")
        traceback.print_exc()
        input("按回车键退出...")

if __name__ == "__main__":
    main()
