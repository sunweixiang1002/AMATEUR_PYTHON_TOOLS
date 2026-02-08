import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from tkinter import font
import struct
import os
import sys
from pathlib import Path
import hashlib
from datetime import datetime
import threading
import traceback
import webbrowser

class BinFileMerger:
    """二进制文件合并工具"""
    
    @staticmethod
    def read_bin_file(file_path):
        """读取二进制文件"""
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            return data, len(data)
        except Exception as e:
            raise Exception(f"读取文件失败: {file_path}\n{str(e)}")
    
    @staticmethod
    def calculate_checksum(data):
        """计算校验和"""
        # 简单的校验和（所有字节相加取低8位）
        checksum = sum(data) & 0xFF
        return checksum
    
    @staticmethod
    def calculate_crc32(data):
        """计算CRC32"""
        import zlib
        return zlib.crc32(data) & 0xFFFFFFFF
    
    @staticmethod
    def align_data(data, alignment=4, fill_byte=0xFF):
        """对齐数据（只在数据末尾对齐）"""
        if len(data) % alignment != 0:
            padding = bytes([fill_byte] * (alignment - (len(data) % alignment)))
            return data + padding
        return data
    
    @staticmethod
    def merge_files(files_info, output_path, chip_size=None, fill_byte=0xFF, 
                   add_header=False, align_size=4, gap_fill=True, show_progress=None):
        """
        合并多个二进制文件
        
        Args:
            files_info: 文件信息列表 [(文件路径, 起始地址), ...]
            output_path: 输出文件路径
            chip_size: 芯片大小（可选）
            fill_byte: 填充字节
            add_header: 是否添加文件头
            align_size: 对齐字节数
            gap_fill: 是否填充文件间的空隙
            show_progress: 进度回调函数
            
        Returns:
            合并结果信息
        """
        try:
            # 按地址排序
            files_info.sort(key=lambda x: x[1])
            
            # 读取所有文件
            files_data = []
            total_info = ""
            
            for i, (file_path, start_addr) in enumerate(files_info):
                if show_progress:
                    show_progress((i * 20) // len(files_info), f"读取文件 {os.path.basename(file_path)}...")
                
                data, size = BinFileMerger.read_bin_file(file_path)
                files_data.append((start_addr, data))
                
                # 文件信息
                file_name = os.path.basename(file_path)
                checksum = BinFileMerger.calculate_checksum(data)
                crc32 = BinFileMerger.calculate_crc32(data)
                
                total_info += f"文件 {i+1}: {file_name}\n"
                total_info += f"  地址: 0x{start_addr:08X}\n"
                total_info += f"  大小: {size} 字节 (0x{size:04X})\n"
                total_info += f"  结束地址: 0x{start_addr + size - 1:08X}\n"
                total_info += f"  校验和: 0x{checksum:02X}\n"
                total_info += f"  CRC32: 0x{crc32:08X}\n"
                total_info += "-" * 50 + "\n"
            
            if show_progress:
                show_progress(20, "检查文件重叠...")
            
            # 检查是否有重叠
            for i in range(len(files_data) - 1):
                start1, data1 = files_data[i]
                start2, data2 = files_data[i + 1]
                end1 = start1 + len(data1) - 1
                
                if end1 >= start2:
                    overlap = end1 - start2 + 1
                    return False, f"错误: 文件重叠！\n" \
                                 f"文件 {i+1} 结束地址: 0x{end1:08X}\n" \
                                 f"文件 {i+2} 起始地址: 0x{start2:08X}\n" \
                                 f"重叠大小: {overlap} 字节"
            
            # 计算输出文件大小
            if chip_size:
                max_end_addr = max(start_addr + len(data) for start_addr, data in files_data)
                output_size = max(chip_size, max_end_addr)
            else:
                last_file_addr, last_file_data = files_data[-1]
                output_size = last_file_addr + len(last_file_data)
            
            # 创建输出缓冲区
            if show_progress:
                show_progress(30, "创建输出缓冲区...")
            
            output_data = bytearray()
            current_pos = 0
            gap_info = ""
            
            for idx, (start_addr, data) in enumerate(files_data):
                if show_progress:
                    show_progress(30 + (idx * 50) // len(files_data), 
                                 f"处理文件 {idx+1}/{len(files_data)}...")
                
                # 如果当前地址小于文件起始地址，说明有间隙
                if current_pos < start_addr:
                    gap_size = start_addr - current_pos
                    if gap_fill:
                        # 填充间隙
                        output_data.extend(bytes([fill_byte] * gap_size))
                        gap_info += f"间隙填充: 0x{current_pos:08X} - 0x{start_addr-1:08X} ({gap_size} 字节)\n"
                    else:
                        # 不填充，直接跳过
                        gap_info += f"间隙跳过: 0x{current_pos:08X} - 0x{start_addr-1:08X} ({gap_size} 字节，未填充)\n"
                    current_pos = start_addr
                
                # 检查是否超出芯片大小
                if chip_size and start_addr + len(data) > chip_size:
                    return False, f"错误: 文件超出芯片范围！\n" \
                                 f"地址: 0x{start_addr:08X}\n" \
                                 f"大小: {len(data)} 字节\n" \
                                 f"芯片大小: {chip_size} 字节"
                
                # 对齐数据
                if align_size > 1:
                    data = BinFileMerger.align_data(data, align_size, fill_byte)
                
                # 添加文件数据
                output_data.extend(data)
                current_pos += len(data)
            
            if show_progress:
                show_progress(80, "计算校验值...")
            
            # 添加文件头（可选）
            if add_header:
                header = BinFileMerger.create_header(files_info, output_data, fill_byte)
                output_data = header + output_data
            
            # 写入输出文件
            if show_progress:
                show_progress(90, "写入输出文件...")
            
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            with open(output_path, 'wb') as f:
                f.write(output_data)
            
            # 统计信息
            actual_output_size = len(output_data)
            used_size = sum(len(data) for _, data in files_data)
            gap_size = actual_output_size - used_size
            
            if chip_size:
                free_size = chip_size - actual_output_size if chip_size > actual_output_size else 0
            else:
                free_size = 0
            
            # 输出信息
            result_info = "=" * 60 + "\n"
            result_info += "文件合并完成！\n"
            result_info += "=" * 60 + "\n\n"
            result_info += total_info
            
            if gap_info:
                result_info += "\n间隙信息:\n"
                result_info += gap_info
            
            result_info += "\n合并统计:\n"
            result_info += f"• 输出文件: {os.path.basename(output_path)}\n"
            result_info += f"• 输出路径: {output_path}\n"
            result_info += f"• 实际大小: {actual_output_size} 字节 (0x{actual_output_size:08X})\n"
            result_info += f"• 文件数据: {used_size} 字节 (0x{used_size:08X})\n"
            result_info += f"• 间隙填充: {gap_size} 字节 (0x{gap_size:08X})\n"
            
            if chip_size:
                result_info += f"• 芯片大小: {chip_size} 字节 (0x{chip_size:08X})\n"
                result_info += f"• 剩余空间: {free_size} 字节 (0x{free_size:08X})\n"
                chip_usage = (used_size / chip_size) * 100 if chip_size > 0 else 0
                result_info += f"• 芯片使用率: {chip_usage:.1f}%\n"
            
            result_info += f"• 填充字节: 0x{fill_byte:02X}\n"
            result_info += f"• 对齐: {align_size} 字节\n"
            
            # 计算整体校验值
            overall_checksum = BinFileMerger.calculate_checksum(output_data)
            overall_crc32 = BinFileMerger.calculate_crc32(output_data)
            result_info += f"• 整体校验和: 0x{overall_checksum:02X}\n"
            result_info += f"• 整体CRC32: 0x{overall_crc32:08X}\n"
            result_info += f"• 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            
            if show_progress:
                show_progress(100, "合并完成！")
            
            return True, result_info
            
        except Exception as e:
            return False, f"合并失败: {str(e)}\n\n{traceback.format_exc()}"
    
    @staticmethod
    def create_header(files_info, merged_data, fill_byte):
        """创建自定义文件头"""
        header = bytearray()
        
        # 魔数标识
        header.extend(b'BINM')  # 4字节魔数
        
        # 版本号
        header.extend(struct.pack('<H', 0x0100))  # 版本1.0
        
        # 文件数量
        header.extend(struct.pack('<B', len(files_info)))  # 1字节文件数
        
        # 保留字节
        header.extend(bytes([fill_byte] * 9))
        
        # 每个文件的信息（最大支持16个文件）
        for i, (file_path, start_addr) in enumerate(files_info[:16]):
            data, size = BinFileMerger.read_bin_file(file_path)
            
            # 文件名（最多20字节）
            filename = os.path.basename(file_path)[:20].encode('ascii', 'ignore')
            filename = filename.ljust(20, b'\x00')
            header.extend(filename)
            
            # 起始地址和大小
            header.extend(struct.pack('<I', start_addr))  # 4字节地址
            header.extend(struct.pack('<I', size))        # 4字节大小
            
            # 校验和
            checksum = BinFileMerger.calculate_checksum(data)
            header.extend(struct.pack('<B', checksum))    # 1字节校验和
            
            # 保留字节
            header.extend(bytes([fill_byte] * 7))
        
        # 对齐到512字节
        if len(header) % 512 != 0:
            padding = bytes([fill_byte] * (512 - (len(header) % 512)))
            header.extend(padding)
        
        return header

class EmbeddedBinMergerGUI:
    """嵌入式二进制文件合并工具GUI"""
    
    # 常用芯片配置（类属性）
    CHIP_PRESETS = {
        "STM32F103C8T6": {"size": 0x20000, "desc": "128KB Flash"},
        "STM32F103RET6": {"size": 0x80000, "desc": "512KB Flash"},
        "STM32F407VET6": {"size": 0x80000, "desc": "512KB Flash"},
        "STM32F429IGT6": {"size": 0x200000, "desc": "2MB Flash"},
        "ESP32-C3": {"size": 0x400000, "desc": "4MB Flash"},
        "ESP32-S3": {"size": 0x800000, "desc": "8MB Flash"},
        "ESP8266": {"size": 0x200000, "desc": "2MB Flash"},
        "GD32F103C8T6": {"size": 0x20000, "desc": "64KB Flash"},
        "AT32F403A": {"size": 0x80000, "desc": "512KB Flash"},
        "自定义": {"size": 0, "desc": "自定义大小"}
    }
    
    def __init__(self, root):
        self.root = root
        self.root.title("嵌入式二进制文件合并工具 v2.0")
        self.root.geometry("1200x800")
        
        # 设置窗口最小尺寸
        self.root.minsize(1000, 700)
        
        # 初始化颜色变量（必须在调用任何UI方法之前）
        self._init_colors()
        
        # 设置图标
        try:
            self.root.iconbitmap(default=self.get_icon_path())
        except:
            pass
        
        # 文件列表
        self.files_list = []  # [(file_path, address), ...]
        
        # 创建界面
        self.create_widgets()
        
        # 设置样式
        self.setup_styles()
        
        # 绑定快捷键
        self.setup_shortcuts()
        
        # 加载上次的配置
        self.load_config()
    
    def _init_colors(self):
        """初始化颜色变量"""
        # 颜色定义
        self.bg_color = "#f8f9fa"
        self.primary_color = "#2196F3"
        self.success_color = "#4CAF50"
        self.warning_color = "#FF9800"
        self.error_color = "#f44336"
        self.info_color = "#00BCD4"
    
    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        style.theme_use('clam')
        
        self.root.configure(bg=self.bg_color)
        
        # 标签框样式
        style.configure('TLabelframe', background=self.bg_color)
        style.configure('TLabelframe.Label', background=self.bg_color, foreground="#333")
        
        # 按钮样式
        style.configure('Primary.TButton', 
                       padding=8,
                       font=('Segoe UI', 10),
                       background=self.primary_color,
                       foreground='white')
        
        style.configure('Success.TButton',
                       padding=8,
                       font=('Segoe UI', 10),
                       background=self.success_color,
                       foreground='white')
        
        style.configure('Warning.TButton',
                       padding=8,
                       font=('Segoe UI', 10),
                       background=self.warning_color,
                       foreground='white')
        
        style.configure('Info.TButton',
                       padding=8,
                       font=('Segoe UI', 10),
                       background=self.info_color,
                       foreground='white')
        
        # 树状视图样式
        style.configure('Treeview', 
                       font=('Segoe UI', 9),
                       rowheight=25)
        style.configure('Treeview.Heading', 
                       font=('Segoe UI', 10, 'bold'),
                       background='#e9ecef')
        
        # 进度条样式
        style.configure('green.Horizontal.TProgressbar',
                       background=self.success_color)
    
    def setup_shortcuts(self):
        """设置快捷键"""
        # Ctrl+O 添加文件
        self.root.bind('<Control-o>', lambda e: self.add_file())
        # Ctrl+D 添加文件夹
        self.root.bind('<Control-d>', lambda e: self.add_folder())
        # Delete 删除选中文件
        self.root.bind('<Delete>', lambda e: self.delete_selected())
        # Ctrl+M 开始合并
        self.root.bind('<Control-m>', lambda e: self.start_merge())
        # Ctrl+Q 退出
        self.root.bind('<Control-q>', lambda e: self.root.destroy())
        # F1 帮助
        self.root.bind('<F1>', lambda e: self.show_help())
    
    def get_icon_path(self):
        """获取图标路径"""
        if hasattr(sys, '_MEIPASS'):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        
        # 尝试多个可能的图标文件
        icon_files = ["icon.ico", "app.ico", "favicon.ico"]
        for icon_file in icon_files:
            icon_path = os.path.join(base_path, icon_file)
            if os.path.exists(icon_path):
                return icon_path
        
        # 如果没有找到图标文件，返回None
        return None
    
    def create_widgets(self):
        """创建界面控件"""
        
        # 主菜单
        self.create_menu()
        
        # 标题
        title_frame = tk.Frame(self.root, bg=self.primary_color)
        title_frame.pack(fill="x", pady=(0, 15))
        
        title_label = tk.Label(
            title_frame,
            text="嵌入式二进制文件合并工具",
            font=('Segoe UI', 20, 'bold'),
            bg=self.primary_color,
            fg="white"
        )
        title_label.pack(pady=15)
        
        subtitle_label = tk.Label(
            title_frame,
            text="合并 BootLoader、App 固件，支持地址偏移、填充、校验等功能",
            font=('Segoe UI', 10),
            bg=self.primary_color,
            fg="#E3F2FD"
        )
        subtitle_label.pack(pady=(0, 15))
        
        # 主内容区域
        main_frame = tk.Frame(self.root, bg=self.bg_color)
        main_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        
        # 左侧：文件管理
        left_frame = tk.LabelFrame(
            main_frame,
            text="📁 文件管理",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333",
            padx=15,
            pady=15
        )
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        # 文件列表表格
        file_list_frame = tk.Frame(left_frame, bg=self.bg_color)
        file_list_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        # 创建表格
        self.create_file_table(file_list_frame)
        
        # 文件操作按钮
        self.create_file_buttons(left_frame)
        
        # 文件信息显示
        self.create_file_info_panel(left_frame)
        
        # 右侧：设置和操作
        right_frame = tk.Frame(main_frame, bg=self.bg_color)
        right_frame.pack(side="right", fill="both", expand=True)
        
        # 设置区域
        self.create_settings_panel(right_frame)
        
        # 操作按钮区域
        self.create_action_panel(right_frame)
        
        # 结果区域
        self.create_result_panel(right_frame)
        
        # 状态栏
        self.create_status_bar()
    
    def create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="添加文件 (Ctrl+O)", command=self.add_file)
        file_menu.add_command(label="添加文件夹 (Ctrl+D)", command=self.add_folder)
        file_menu.add_separator()
        file_menu.add_command(label="保存配置", command=self.save_config)
        file_menu.add_command(label="加载配置", command=self.load_config_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="退出 (Ctrl+Q)", command=self.root.destroy)
        
        # 编辑菜单
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="编辑", menu=edit_menu)
        edit_menu.add_command(label="上移选中", command=self.move_up)
        edit_menu.add_command(label="下移选中", command=self.move_down)
        edit_menu.add_separator()
        edit_menu.add_command(label="删除选中 (Delete)", command=self.delete_selected)
        edit_menu.add_command(label="清空列表", command=self.clear_files)
        edit_menu.add_separator()
        edit_menu.add_command(label="编辑选中文件地址", command=self.edit_selected_address)
        
        # 工具菜单
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="批量设置地址", command=self.batch_set_address)
        tools_menu.add_command(label="检查地址冲突", command=self.check_address_conflicts)
        tools_menu.add_separator()
        tools_menu.add_command(label="生成地址映射表", command=self.generate_address_map)
        tools_menu.add_command(label="导出配置为JSON", command=self.export_config_json)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明 (F1)", command=self.show_help)
        help_menu.add_command(label="查看示例", command=self.show_examples)
        help_menu.add_separator()
        help_menu.add_command(label="关于", command=self.show_about)
        help_menu.add_command(label="检查更新", command=self.check_for_updates)
    
    def create_file_table(self, parent):
        """创建文件表格"""
        # 表格容器
        table_container = tk.Frame(parent, bg=self.bg_color)
        table_container.pack(fill="both", expand=True)
        
        # 表格标题
        header_frame = tk.Frame(table_container, bg='#e9ecef')
        header_frame.pack(fill="x")
        
        columns = ["#", "文件", "地址", "大小", "校验和", "操作"]
        col_widths = [40, 250, 120, 80, 80, 80]
        
        for i, (col, width) in enumerate(zip(columns, col_widths)):
            lbl = tk.Label(header_frame, text=col, bg='#e9ecef', fg='#333',
                          font=('Segoe UI', 10, 'bold'), padx=5, pady=5)
            if i < len(col_widths) - 1:
                lbl.pack(side="left", fill="x", expand=(i==1))  # 文件名列扩展
            else:
                lbl.pack(side="left", padx=(0, 17))  # 操作列固定
        
        # 表格（使用Listbox替代Treeview以简化）
        table_frame = tk.Frame(table_container, bg='white')
        table_frame.pack(fill="both", expand=True)
        
        # 创建水平和垂直滚动条
        v_scrollbar = tk.Scrollbar(table_frame, orient="vertical")
        h_scrollbar = tk.Scrollbar(table_frame, orient="horizontal")
        
        # 创建Listbox
        self.file_listbox = tk.Listbox(
            table_frame,
            yscrollcommand=v_scrollbar.set,
            xscrollcommand=h_scrollbar.set,
            bg='white',
            fg='#333',
            selectbackground=self.primary_color,
            selectforeground='white',
            font=('Consolas', 10),
            height=8,
            activestyle='none'
        )
        
        # 配置滚动条
        v_scrollbar.config(command=self.file_listbox.yview)
        h_scrollbar.config(command=self.file_listbox.xview)
        
        # 布局
        self.file_listbox.pack(side="left", fill="both", expand=True)
        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")
        
        # 绑定双击事件
        self.file_listbox.bind('<Double-Button-1>', lambda e: self.edit_selected_address())
        self.file_listbox.bind('<<ListboxSelect>>', self.on_file_select)
    
    def create_file_buttons(self, parent):
        """创建文件操作按钮"""
        button_frame = tk.Frame(parent, bg=self.bg_color)
        button_frame.pack(fill="x", pady=(10, 0))
        
        buttons = [
            ("添加文件", self.add_file, self.primary_color),
            ("添加文件夹", self.add_folder, self.primary_color),
            ("上移", self.move_up, self.warning_color),
            ("下移", self.move_down, self.warning_color),
            ("删除", self.delete_selected, self.error_color),
            ("清空", self.clear_files, self.error_color),
            ("编辑地址", self.edit_selected_address, self.info_color),
        ]
        
        for text, command, color in buttons:
            btn = tk.Button(
                button_frame,
                text=text,
                command=command,
                bg=color,
                fg='white',
                font=('Segoe UI', 9),
                padx=12,
                pady=6,
                relief=tk.FLAT,
                cursor="hand2"
            )
            btn.pack(side="left", padx=2)
            
            # 添加悬停效果
            def make_hover_effect(button, base_color):
                def on_enter(e):
                    r, g, b = int(base_color[1:3], 16), int(base_color[3:5], 16), int(base_color[5:7], 16)
                    darker = f'#{max(0, r-30):02x}{max(0, g-30):02x}{max(0, b-30):02x}'
                    button.config(bg=darker)
                
                def on_leave(e):
                    button.config(bg=base_color)
                
                button.bind("<Enter>", on_enter)
                button.bind("<Leave>", on_leave)
            
            make_hover_effect(btn, color)
    
    def create_file_info_panel(self, parent):
        """创建文件信息面板"""
        info_frame = tk.LabelFrame(
            parent,
            text="ℹ️ 文件信息",
            font=('Segoe UI', 10, 'bold'),
            bg=self.bg_color,
            fg="#555",
            padx=10,
            pady=10
        )
        info_frame.pack(fill="x", pady=(10, 0))
        
        self.file_info_text = scrolledtext.ScrolledText(
            info_frame,
            height=6,
            font=('Consolas', 9),
            wrap=tk.WORD,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        self.file_info_text.pack(fill="both", expand=True)
        
        # 设置为只读
        self.file_info_text.config(state=tk.NORMAL)
        self.file_info_text.insert(1.0, "选择文件查看详细信息...")
        self.file_info_text.config(state=tk.DISABLED)
    
    def create_settings_panel(self, parent):
        """创建设置面板"""
        settings_frame = tk.LabelFrame(
            parent,
            text="⚙️ 合并设置",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333",
            padx=15,
            pady=15
        )
        settings_frame.pack(fill="x", pady=(0, 10))
        
        # 芯片设置
        self.create_chip_settings(settings_frame)
        
        # 填充设置
        self.create_fill_settings(settings_frame)
        
        # 输出设置
        self.create_output_settings(settings_frame)
        
        # 其他选项
        self.create_other_options(settings_frame)
    
    def create_chip_settings(self, parent):
        """创建芯片设置"""
        chip_frame = tk.Frame(parent, bg=self.bg_color)
        chip_frame.pack(fill="x", pady=5)
        
        tk.Label(
            chip_frame,
            text="芯片型号:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 5))
        
        self.chip_var = tk.StringVar(value="STM32F103C8T6")
        chip_combo = ttk.Combobox(
            chip_frame,
            textvariable=self.chip_var,
            values=list(self.CHIP_PRESETS.keys()),
            state="readonly",
            width=20,
            font=('Segoe UI', 10)
        )
        chip_combo.pack(side="left", padx=5)
        chip_combo.bind('<<ComboboxSelected>>', self.on_chip_select)
        
        # 显示芯片描述
        self.chip_desc_var = tk.StringVar(value="64KB Flash")
        chip_desc_label = tk.Label(
            chip_frame,
            textvariable=self.chip_desc_var,
            font=('Segoe UI', 9),
            bg=self.bg_color,
            fg="#666"
        )
        chip_desc_label.pack(side="left", padx=10)
        
        # Flash大小输入
        size_frame = tk.Frame(parent, bg=self.bg_color)
        size_frame.pack(fill="x", pady=5)
        
        tk.Label(
            size_frame,
            text="Flash大小:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 5))
        
        self.size_var = tk.StringVar(value="0x20000")
        size_entry = tk.Entry(
            size_frame,
            textvariable=self.size_var,
            font=('Consolas', 10),
            width=15,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        size_entry.pack(side="left", padx=5)
        
        tk.Label(
            size_frame,
            text="字节 (0x开头为十六进制)",
            font=('Segoe UI', 9),
            bg=self.bg_color,
            fg="#666"
        ).pack(side="left", padx=5)
    
    def create_fill_settings(self, parent):
        """创建填充设置"""
        fill_frame = tk.Frame(parent, bg=self.bg_color)
        fill_frame.pack(fill="x", pady=5)
        
        tk.Label(
            fill_frame,
            text="填充字节:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 5))
        
        self.fill_var = tk.StringVar(value="0xFF")
        fill_combo = ttk.Combobox(
            fill_frame,
            textvariable=self.fill_var,
            values=["0xFF", "0x00", "0xAA", "0x55", "0x7F", "0x80", "0xF0", "0x0F"],
            width=8,
            font=('Segoe UI', 10)
        )
        fill_combo.pack(side="left", padx=5)
        
        tk.Label(
            fill_frame,
            text="对齐字节:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(20, 5))
        
        self.align_var = tk.StringVar(value="4")
        align_combo = ttk.Combobox(
            fill_frame,
            textvariable=self.align_var,
            values=["1", "2", "4", "8", "16", "32", "64", "128", "256", "512", "1024"],
            width=8,
            font=('Segoe UI', 10)
        )
        align_combo.pack(side="left", padx=5)
    
    def create_output_settings(self, parent):
        """创建输出设置"""
        # 输出目录
        output_frame = tk.Frame(parent, bg=self.bg_color)
        output_frame.pack(fill="x", pady=10)
        
        tk.Label(
            output_frame,
            text="输出目录:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 5))
        
        self.output_dir_var = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Desktop"))
        output_entry = tk.Entry(
            output_frame,
            textvariable=self.output_dir_var,
            font=('Segoe UI', 10),
            width=30,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        output_entry.pack(side="left", padx=5, fill="x", expand=True)
        
        ttk.Button(
            output_frame,
            text="浏览",
            command=self.browse_output_dir,
            width=8,
            style='Info.TButton'
        ).pack(side="left", padx=5)
        
        # 输出文件名
        filename_frame = tk.Frame(parent, bg=self.bg_color)
        filename_frame.pack(fill="x", pady=5)
        
        tk.Label(
            filename_frame,
            text="输出文件名:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 5))
        
        self.filename_var = tk.StringVar(value="merged_firmware.bin")
        filename_entry = tk.Entry(
            filename_frame,
            textvariable=self.filename_var,
            font=('Segoe UI', 10),
            width=20,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        filename_entry.pack(side="left", padx=5)
        
        # 打开文件夹按钮
        ttk.Button(
            filename_frame,
            text="打开文件夹",
            command=self.open_output_folder,
            width=10,
            style='Info.TButton'
        ).pack(side="left", padx=5)
    
    def create_other_options(self, parent):
        """创建其他选项"""
        options_frame = tk.Frame(parent, bg=self.bg_color)
        options_frame.pack(fill="x", pady=5)
        
        self.add_header_var = tk.BooleanVar(value=False)
        add_header_check = tk.Checkbutton(
            options_frame,
            text="添加文件头",
            variable=self.add_header_var,
            bg=self.bg_color,
            font=('Segoe UI', 10),
            cursor="hand2"
        )
        add_header_check.pack(side="left", padx=5)
        
        self.gap_fill_var = tk.BooleanVar(value=True)
        gap_fill_check = tk.Checkbutton(
            options_frame,
            text="填充文件间隙",
            variable=self.gap_fill_var,
            bg=self.bg_color,
            font=('Segoe UI', 10),
            cursor="hand2"
        )
        gap_fill_check.pack(side="left", padx=20)
        
        self.verify_checksum_var = tk.BooleanVar(value=True)
        verify_check = tk.Checkbutton(
            options_frame,
            text="验证校验和",
            variable=self.verify_checksum_var,
            bg=self.bg_color,
            font=('Segoe UI', 10),
            cursor="hand2"
        )
        verify_check.pack(side="left", padx=20)
    
    def create_action_panel(self, parent):
        """创建操作面板"""
        action_frame = tk.LabelFrame(
            parent,
            text="🚀 操作",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333",
            padx=15,
            pady=15
        )
        action_frame.pack(fill="x", pady=(0, 10))
        
        # 合并按钮
        self.merge_button = tk.Button(
            action_frame,
            text="合并文件 (Ctrl+M)",
            command=self.start_merge,
            bg=self.success_color,
            fg='white',
            font=('Segoe UI', 11, 'bold'),
            padx=30,
            pady=10,
            relief=tk.FLAT,
            cursor="hand2"
        )
        self.merge_button.pack(pady=5)
        
        # 添加悬停效果
        def on_enter_merge(e):
            self.merge_button.config(bg="#388E3C")
        
        def on_leave_merge(e):
            self.merge_button.config(bg=self.success_color)
        
        self.merge_button.bind("<Enter>", on_enter_merge)
        self.merge_button.bind("<Leave>", on_leave_merge)
        
        # 进度条
        progress_frame = tk.Frame(action_frame, bg=self.bg_color)
        progress_frame.pack(fill="x", pady=10)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            length=300,
            mode='determinate',
            style='green.Horizontal.TProgressbar'
        )
        self.progress_bar.pack(side="left", padx=(0, 10))
        
        self.progress_label = tk.Label(
            progress_frame,
            text="等待操作...",
            font=('Segoe UI', 10),
            bg=self.bg_color,
            fg="#666"
        )
        self.progress_label.pack(side="left")
    
    def create_result_panel(self, parent):
        """创建结果面板"""
        result_frame = tk.LabelFrame(
            parent,
            text="📊 合并结果",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333",
            padx=15,
            pady=15
        )
        result_frame.pack(fill="both", expand=True)
        
        # 结果文本区域
        self.result_text = scrolledtext.ScrolledText(
            result_frame,
            height=12,
            font=('Consolas', 9),
            wrap=tk.WORD,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        self.result_text.pack(fill="both", expand=True)
        
        # 结果操作按钮
        result_buttons_frame = tk.Frame(result_frame, bg=self.bg_color)
        result_buttons_frame.pack(fill="x", pady=(5, 0))
        
        ttk.Button(
            result_buttons_frame,
            text="清空结果",
            command=self.clear_results,
            style='Warning.TButton'
        ).pack(side="left", padx=2)
        
        ttk.Button(
            result_buttons_frame,
            text="复制结果",
            command=self.copy_results,
            style='Info.TButton'
        ).pack(side="left", padx=2)
        
        ttk.Button(
            result_buttons_frame,
            text="保存结果",
            command=self.save_results,
            style='Primary.TButton'
        ).pack(side="left", padx=2)
    
    def create_status_bar(self):
        """创建状态栏"""
        self.status_bar = tk.Frame(self.root, bg='#e0e0e0', height=25)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 左侧状态信息
        self.status_label = tk.Label(
            self.status_bar,
            text="就绪",
            bd=0,
            anchor=tk.W,
            bg='#e0e0e0',
            fg='#333',
            font=('Segoe UI', 9)
        )
        self.status_label.pack(side=tk.LEFT, padx=10)
        
        # 右侧文件统计
        self.file_count_label = tk.Label(
            self.status_bar,
            text="文件: 0",
            bd=0,
            anchor=tk.E,
            bg='#e0e0e0',
            fg='#666',
            font=('Segoe UI', 9)
        )
        self.file_count_label.pack(side=tk.RIGHT, padx=10)
        
        # 中间进度信息（空标签占位）
        tk.Label(
            self.status_bar,
            text="",
            bg='#e0e0e0'
        ).pack(side=tk.RIGHT, expand=True, fill=tk.X)
    
    def update_file_list(self):
        """更新文件列表显示"""
        # 清空当前列表
        self.file_listbox.delete(0, tk.END)
        
        # 添加文件到列表
        for idx, (file_path, address) in enumerate(self.files_list, start=1):
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            checksum = self.calculate_file_checksum(file_path)
            
            # 格式化显示
            display_text = f"{idx:2d}  {file_name:<30}  0x{address:08X}  {file_size:8d} B  0x{checksum:02X}  [编辑]"
            self.file_listbox.insert(tk.END, display_text)
        
        # 更新状态栏
        self.update_status_bar()
        
        # 更新文件信息
        self.update_file_info()
    
    def update_file_info(self):
        """更新文件详细信息"""
        selection = self.file_listbox.curselection()
        if selection:
            index = selection[0]
            if 0 <= index < len(self.files_list):
                file_path, address = self.files_list[index]
                self.show_file_details(file_path, address)
        else:
            self.file_info_text.config(state=tk.NORMAL)
            self.file_info_text.delete(1.0, tk.END)
            
            if self.files_list:
                total_size = sum(os.path.getsize(f[0]) for f in self.files_list)
                info = f"已添加 {len(self.files_list)} 个文件，总大小: {total_size} 字节\n\n"
                info += "选择文件查看详细信息..."
            else:
                info = "没有文件。请点击添加文件按钮开始。"
            
            self.file_info_text.insert(1.0, info)
            self.file_info_text.config(state=tk.DISABLED)
    
    def update_status_bar(self):
        """更新状态栏信息"""
        file_count = len(self.files_list)
        total_size = sum(os.path.getsize(f[0]) for f in self.files_list)
        
        self.status_label.config(text="就绪")
        self.file_count_label.config(text=f"文件: {file_count} 个，总大小: {total_size:,} 字节")
    
    def calculate_file_checksum(self, file_path):
        """计算文件校验和"""
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            return sum(data) & 0xFF
        except:
            return 0
    
    def on_chip_select(self, event=None):
        """芯片选择事件"""
        chip = self.chip_var.get()
        if chip in self.CHIP_PRESETS:
            if chip == "自定义":
                self.size_var.set("0x10000")
                self.chip_desc_var.set("自定义大小")
            else:
                size = self.CHIP_PRESETS[chip]["size"]
                self.size_var.set(f"0x{size:X}")
                self.chip_desc_var.set(self.CHIP_PRESETS[chip]["desc"])
    
    def add_file(self):
        """添加文件"""
        files = filedialog.askopenfilenames(
            title="选择二进制文件",
            filetypes=[
                ("二进制文件", "*.bin"),
                ("Hex文件", "*.hex *.ihx"),
                ("所有文件", "*.*")
            ]
        )
        
        for file_path in files:
            if file_path.lower().endswith(('.hex', '.ihx')):
                response = messagebox.askyesno("Hex文件", 
                    "检测到Hex文件，需要先转换为bin文件。\n是否手动转换后再添加？")
                if response:
                    continue
                else:
                    # 尝试直接添加
                    pass
            
            self.add_file_with_dialog(file_path)
    
    def add_folder(self):
        """添加文件夹"""
        folder = filedialog.askdirectory(title="选择文件夹")
        if folder:
            bin_files = []
            for root, dirs, files in os.walk(folder):
                for file in files:
                    if file.lower().endswith('.bin'):
                        bin_files.append(os.path.join(root, file))
            
            if not bin_files:
                messagebox.showinfo("提示", "文件夹中没有找到.bin文件")
                return
            
            # 批量设置地址
            if len(bin_files) > 1:
                self.batch_add_files(bin_files)
            else:
                for file_path in bin_files:
                    self.add_file_with_dialog(file_path)
    
    def add_file_with_dialog(self, file_path):
        """通过对话框添加文件"""
        try:
            file_size = os.path.getsize(file_path)
            
            # 计算默认地址
            if self.files_list:
                last_file = self.files_list[-1]
                last_size = os.path.getsize(last_file[0])
                default_addr = last_file[1] + last_size
                
                # 对齐到4字节边界
                if default_addr % 4 != 0:
                    default_addr = ((default_addr + 3) // 4) * 4
            else:
                default_addr = 0x08000000  # STM32默认起始地址
            
            # 创建设置地址对话框
            self.create_address_dialog(file_path, file_size, default_addr)
            
        except Exception as e:
            messagebox.showerror("错误", f"无法添加文件:\n{str(e)}")
    
    def create_address_dialog(self, file_path, file_size, default_addr):
        """创建地址设置对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("设置文件地址")
        dialog.geometry("500x250")
        dialog.configure(bg=self.bg_color)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (500 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (250 // 2)
        dialog.geometry(f"+{x}+{y}")
        
        # 内容框架
        content_frame = tk.Frame(dialog, bg=self.bg_color, padx=20, pady=20)
        content_frame.pack(fill="both", expand=True)
        
        # 文件信息
        file_info_frame = tk.Frame(content_frame, bg=self.bg_color)
        file_info_frame.pack(fill="x", pady=(0, 20))
        
        file_name = os.path.basename(file_path)
        tk.Label(
            file_info_frame,
            text=f"文件: {file_name}",
            font=('Segoe UI', 11, 'bold'),
            bg=self.bg_color,
            fg="#333"
        ).pack(anchor="w")
        
        tk.Label(
            file_info_frame,
            text=f"大小: {file_size:,} 字节 (0x{file_size:X})",
            font=('Segoe UI', 10),
            bg=self.bg_color,
            fg="#666"
        ).pack(anchor="w")
        
        tk.Label(
            file_info_frame,
            text=f"路径: {file_path}",
            font=('Segoe UI', 9),
            bg=self.bg_color,
            fg="#666",
            wraplength=400
        ).pack(anchor="w", pady=(5, 0))
        
        # 地址输入
        addr_frame = tk.Frame(content_frame, bg=self.bg_color)
        addr_frame.pack(fill="x", pady=(0, 20))
        
        tk.Label(
            addr_frame,
            text="起始地址:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 10))
        
        addr_var = tk.StringVar(value=f"0x{default_addr:08X}")
        addr_entry = tk.Entry(
            addr_frame,
            textvariable=addr_var,
            font=('Consolas', 11),
            width=20,
            bg='white',
            fg='black',
            relief=tk.FLAT,
            bd=1
        )
        addr_entry.pack(side="left")
        
        # 地址格式提示
        tk.Label(
            addr_frame,
            text="(十六进制，如 0x08000000)",
            font=('Segoe UI', 9),
            bg=self.bg_color,
            fg="#999"
        ).pack(side="left", padx=10)
        
        # 按钮框架
        button_frame = tk.Frame(content_frame, bg=self.bg_color)
        button_frame.pack(fill="x")
        
        def confirm():
            try:
                addr_str = addr_var.get().strip()
                if addr_str.startswith('0x') or addr_str.startswith('0X'):
                    address = int(addr_str, 16)
                else:
                    address = int(addr_str)
                
                # 验证地址有效性
                if address < 0:
                    raise ValueError("地址不能为负数")
                
                # 检查地址冲突
                for existing_path, existing_addr in self.files_list:
                    existing_size = os.path.getsize(existing_path)
                    existing_end = existing_addr + existing_size - 1
                    new_end = address + file_size - 1
                    
                    if (address <= existing_end and new_end >= existing_addr):
                        overlap = min(new_end, existing_end) - max(address, existing_addr) + 1
                        if overlap > 0:
                            response = messagebox.askyesno("地址冲突",
                                f"新文件与现有文件地址重叠 {overlap} 字节。\n是否继续添加？")
                            if not response:
                                return
                            break
                
                # 添加到列表
                self.files_list.append((file_path, address))
                self.update_file_list()
                dialog.destroy()
                
            except ValueError as e:
                messagebox.showerror("错误", f"无效的地址: {str(e)}\n请输入有效的十六进制或十进制地址")
            except Exception as e:
                messagebox.showerror("错误", f"添加文件失败:\n{str(e)}")
        
        def cancel():
            dialog.destroy()
        
        # 确定按钮
        confirm_btn = tk.Button(
            button_frame,
            text="确定",
            command=confirm,
            bg=self.success_color,
            fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=25,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        )
        confirm_btn.pack(side="right", padx=5)
        
        # 取消按钮
        cancel_btn = tk.Button(
            button_frame,
            text="取消",
            command=cancel,
            bg='#f0f0f0',
            fg='#333',
            font=('Segoe UI', 10),
            padx=25,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        )
        cancel_btn.pack(side="right", padx=5)
        
        # 绑定回车键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: cancel())
        
        # 设置焦点到输入框
        addr_entry.focus_set()
        addr_entry.select_range(0, tk.END)
    
    def batch_add_files(self, file_paths):
        """批量添加文件"""
        # 创建批量设置对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("批量添加文件")
        dialog.geometry("600x400")
        dialog.configure(bg=self.bg_color)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (600 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (400 // 2)
        dialog.geometry(f"+{x}+{y}")
        
        # 内容框架
        content_frame = tk.Frame(dialog, bg=self.bg_color, padx=20, pady=20)
        content_frame.pack(fill="both", expand=True)
        
        # 标题
        tk.Label(
            content_frame,
            text=f"批量添加 {len(file_paths)} 个文件",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333"
        ).pack(anchor="w", pady=(0, 10))
        
        # 文件列表框架
        list_frame = tk.Frame(content_frame, bg=self.bg_color)
        list_frame.pack(fill="both", expand=True, pady=(0, 20))
        
        # 滚动条
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")
        
        # 文件列表
        file_listbox = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            bg='white',
            fg='#333',
            font=('Consolas', 9),
            selectmode=tk.EXTENDED
        )
        file_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=file_listbox.yview)
        
        # 添加文件到列表
        for file_path in file_paths:
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            file_listbox.insert(tk.END, f"{file_name} ({file_size:,} 字节)")
        
        # 选择所有文件
        file_listbox.selection_set(0, tk.END)
        
        # 设置选项
        settings_frame = tk.Frame(content_frame, bg=self.bg_color)
        settings_frame.pack(fill="x", pady=(0, 20))
        
        tk.Label(
            settings_frame,
            text="起始地址:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 10))
        
        start_addr_var = tk.StringVar(value="0x08000000")
        start_addr_entry = tk.Entry(
            settings_frame,
            textvariable=start_addr_var,
            font=('Consolas', 10),
            width=15,
            bg='white',
            fg='black'
        )
        start_addr_entry.pack(side="left", padx=(0, 20))
        
        tk.Label(
            settings_frame,
            text="地址增量:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 10))
        
        increment_var = tk.BooleanVar(value=True)
        increment_check = tk.Checkbutton(
            settings_frame,
            variable=increment_var,
            bg=self.bg_color,
            cursor="hand2"
        )
        increment_check.pack(side="left")
        
        # 按钮框架
        button_frame = tk.Frame(content_frame, bg=self.bg_color)
        button_frame.pack(fill="x")
        
        def confirm():
            try:
                # 获取起始地址
                addr_str = start_addr_var.get().strip()
                if addr_str.startswith('0x') or addr_str.startswith('0X'):
                    current_addr = int(addr_str, 16)
                else:
                    current_addr = int(addr_str)
                
                # 获取选中的文件索引
                selected_indices = file_listbox.curselection()
                if not selected_indices:
                    messagebox.showwarning("警告", "请选择要添加的文件")
                    return
                
                # 按顺序添加选中的文件
                for idx in selected_indices:
                    file_path = file_paths[idx]
                    file_size = os.path.getsize(file_path)
                    
                    # 检查地址冲突
                    conflict = False
                    for existing_path, existing_addr in self.files_list:
                        existing_size = os.path.getsize(existing_path)
                        existing_end = existing_addr + existing_size - 1
                        new_end = current_addr + file_size - 1
                        
                        if (current_addr <= existing_end and new_end >= existing_addr):
                            conflict = True
                            break
                    
                    if not conflict:
                        self.files_list.append((file_path, current_addr))
                    
                    # 如果需要增量地址
                    if increment_var.get():
                        current_addr += file_size
                        # 对齐到4字节
                        if current_addr % 4 != 0:
                            current_addr = ((current_addr + 3) // 4) * 4
                
                self.update_file_list()
                dialog.destroy()
                messagebox.showinfo("完成", f"成功添加 {len(selected_indices)} 个文件")
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的地址")
            except Exception as e:
                messagebox.showerror("错误", f"批量添加失败:\n{str(e)}")
        
        def cancel():
            dialog.destroy()
        
        # 确定按钮
        tk.Button(
            button_frame,
            text="确定添加",
            command=confirm,
            bg=self.success_color,
            fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=20,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(side="right", padx=5)
        
        # 取消按钮
        tk.Button(
            button_frame,
            text="取消",
            command=cancel,
            bg='#f0f0f0',
            fg='#333',
            font=('Segoe UI', 10),
            padx=20,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(side="right", padx=5)
        
        # 绑定回车键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: cancel())
    
    def move_up(self):
        """上移选中文件"""
        selection = self.file_listbox.curselection()
        if selection:
            index = selection[0]
            if index > 0:
                # 交换列表中的位置
                self.files_list[index], self.files_list[index-1] = self.files_list[index-1], self.files_list[index]
                self.update_file_list()
                # 保持选中状态
                self.file_listbox.selection_set(index-1)
    
    def move_down(self):
        """下移选中文件"""
        selection = self.file_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.files_list) - 1:
                # 交换列表中的位置
                self.files_list[index], self.files_list[index+1] = self.files_list[index+1], self.files_list[index]
                self.update_file_list()
                # 保持选中状态
                self.file_listbox.selection_set(index+1)
    
    def delete_selected(self):
        """删除选中文件"""
        selection = self.file_listbox.curselection()
        if selection:
            indices = list(selection)
            # 从大到小删除，避免索引变化
            for index in sorted(indices, reverse=True):
                if 0 <= index < len(self.files_list):
                    self.files_list.pop(index)
            self.update_file_list()
    
    def clear_files(self):
        """清空文件列表"""
        if self.files_list:
            if messagebox.askyesno("确认", f"确定要清空所有 {len(self.files_list)} 个文件吗？"):
                self.files_list.clear()
                self.update_file_list()
    
    def edit_selected_address(self):
        """编辑选中文件的地址"""
        selection = self.file_listbox.curselection()
        if selection and len(selection) == 1:
            index = selection[0]
            if 0 <= index < len(self.files_list):
                file_path, old_address = self.files_list[index]
                file_size = os.path.getsize(file_path)
                
                # 创建编辑对话框
                self.create_address_dialog(file_path, file_size, old_address)
                
                # 删除旧记录
                self.files_list.pop(index)
                self.update_file_list()
    
    def batch_set_address(self):
        """批量设置地址"""
        if not self.files_list:
            messagebox.showwarning("警告", "请先添加文件")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("批量设置地址")
        dialog.geometry("400x300")
        dialog.configure(bg=self.bg_color)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (400 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (300 // 2)
        dialog.geometry(f"+{x}+{y}")
        
        content_frame = tk.Frame(dialog, bg=self.bg_color, padx=20, pady=20)
        content_frame.pack(fill="both", expand=True)
        
        tk.Label(
            content_frame,
            text="批量设置地址",
            font=('Segoe UI', 12, 'bold'),
            bg=self.bg_color,
            fg="#333"
        ).pack(anchor="w", pady=(0, 10))
        
        tk.Label(
            content_frame,
            text=f"将对 {len(self.files_list)} 个文件进行批量设置",
            font=('Segoe UI', 10),
            bg=self.bg_color,
            fg="#666"
        ).pack(anchor="w", pady=(0, 20))
        
        # 起始地址
        addr_frame = tk.Frame(content_frame, bg=self.bg_color)
        addr_frame.pack(fill="x", pady=(0, 10))
        
        tk.Label(
            addr_frame,
            text="起始地址:",
            font=('Segoe UI', 10),
            bg=self.bg_color
        ).pack(side="left", padx=(0, 10))
        
        start_addr_var = tk.StringVar(value="0x08000000")
        tk.Entry(
            addr_frame,
            textvariable=start_addr_var,
            font=('Consolas', 10),
            width=15,
            bg='white',
            fg='black'
        ).pack(side="left")
        
        # 地址增量选项
        inc_frame = tk.Frame(content_frame, bg=self.bg_color)
        inc_frame.pack(fill="x", pady=(0, 20))
        
        inc_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            inc_frame,
            text="自动递增地址（根据文件大小）",
            variable=inc_var,
            bg=self.bg_color,
            font=('Segoe UI', 10),
            cursor="hand2"
        ).pack(anchor="w")
        
        align_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            inc_frame,
            text="对齐到4字节边界",
            variable=align_var,
            bg=self.bg_color,
            font=('Segoe UI', 10),
            cursor="hand2"
        ).pack(anchor="w", pady=(5, 0))
        
        def apply():
            try:
                # 获取起始地址
                addr_str = start_addr_var.get().strip()
                if addr_str.startswith('0x') or addr_str.startswith('0X'):
                    current_addr = int(addr_str, 16)
                else:
                    current_addr = int(addr_str)
                
                # 更新所有文件的地址
                new_files_list = []
                for file_path, _ in self.files_list:
                    file_size = os.path.getsize(file_path)
                    new_files_list.append((file_path, current_addr))
                    
                    if inc_var.get():
                        current_addr += file_size
                        if align_var.get() and current_addr % 4 != 0:
                            current_addr = ((current_addr + 3) // 4) * 4
                
                self.files_list = new_files_list
                self.update_file_list()
                dialog.destroy()
                messagebox.showinfo("完成", "批量设置地址完成")
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的地址")
        
        def cancel():
            dialog.destroy()
        
        # 按钮框架
        button_frame = tk.Frame(content_frame, bg=self.bg_color)
        button_frame.pack(fill="x", pady=(20, 0))
        
        tk.Button(
            button_frame,
            text="应用",
            command=apply,
            bg=self.success_color,
            fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=20,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(side="right", padx=5)
        
        tk.Button(
            button_frame,
            text="取消",
            command=cancel,
            bg='#f0f0f0',
            fg='#333',
            font=('Segoe UI', 10),
            padx=20,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(side="right", padx=5)
        
        dialog.bind('<Return>', lambda e: apply())
        dialog.bind('<Escape>', lambda e: cancel())
    
    def check_address_conflicts(self):
        """检查地址冲突"""
        if len(self.files_list) < 2:
            messagebox.showinfo("提示", "至少需要2个文件才能检查地址冲突")
            return
        
        conflicts = []
        for i in range(len(self.files_list)):
            for j in range(i + 1, len(self.files_list)):
                file1_path, addr1 = self.files_list[i]
                file2_path, addr2 = self.files_list[j]
                
                size1 = os.path.getsize(file1_path)
                size2 = os.path.getsize(file2_path)
                
                end1 = addr1 + size1 - 1
                end2 = addr2 + size2 - 1
                
                if (addr1 <= end2 and end1 >= addr2):
                    overlap = min(end1, end2) - max(addr1, addr2) + 1
                    conflicts.append({
                        'file1': os.path.basename(file1_path),
                        'addr1': addr1,
                        'file2': os.path.basename(file2_path),
                        'addr2': addr2,
                        'overlap': overlap
                    })
        
        if conflicts:
            conflict_text = "发现地址冲突:\n\n"
            for i, conflict in enumerate(conflicts, 1):
                conflict_text += f"{i}. {conflict['file1']} (0x{conflict['addr1']:08X}) 与 "
                conflict_text += f"{conflict['file2']} (0x{conflict['addr2']:08X}) 重叠 {conflict['overlap']} 字节\n"
            
            self.result_text.config(state=tk.NORMAL)
            self.result_text.delete(1.0, tk.END)
            self.result_text.insert(1.0, conflict_text)
            self.result_text.config(state=tk.DISABLED)
            
            messagebox.showwarning("地址冲突", f"发现 {len(conflicts)} 处地址冲突，详情见结果面板")
        else:
            messagebox.showinfo("检查完成", "未发现地址冲突")
    
    def generate_address_map(self):
        """生成地址映射表"""
        if not self.files_list:
            messagebox.showwarning("警告", "请先添加文件")
            return
        
        # 按地址排序
        sorted_files = sorted(self.files_list, key=lambda x: x[1])
        
        map_text = "地址映射表:\n"
        map_text += "=" * 80 + "\n"
        map_text += "起始地址    结束地址    大小        文件名\n"
        map_text += "=" * 80 + "\n"
        
        total_size = 0
        last_end = -1
        
        for file_path, address in sorted_files:
            file_size = os.path.getsize(file_path)
            end_address = address + file_size - 1
            file_name = os.path.basename(file_path)
            
            # 检查间隙
            if last_end >= 0 and address > last_end + 1:
                gap_size = address - last_end - 1
                map_text += f"{'':12} {'':12} {gap_size:10d}  <间隙 {gap_size} 字节>\n"
            
            map_text += f"0x{address:08X} 0x{end_address:08X} {file_size:10d}  {file_name}\n"
            
            total_size += file_size
            last_end = end_address
        
        map_text += "=" * 80 + "\n"
        map_text += f"总计: {len(self.files_list)} 个文件, {total_size} 字节\n"
        
        # 显示在结果面板
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(1.0, map_text)
        self.result_text.config(state=tk.DISABLED)
        
        messagebox.showinfo("地址映射表", "地址映射表已生成，请查看结果面板")
    
    def browse_output_dir(self):
        """浏览输出目录"""
        directory = filedialog.askdirectory(
            title="选择输出目录",
            initialdir=self.output_dir_var.get()
        )
        if directory:
            self.output_dir_var.set(directory)
    
    def open_output_folder(self):
        """打开输出文件夹"""
        output_dir = self.output_dir_var.get()
        if os.path.exists(output_dir):
            try:
                if sys.platform == 'win32':
                    os.startfile(output_dir)
                elif sys.platform == 'darwin':  # macOS
                    os.system(f'open "{output_dir}"')
                else:  # Linux
                    os.system(f'xdg-open "{output_dir}"')
            except Exception as e:
                messagebox.showerror("错误", f"无法打开文件夹:\n{str(e)}")
        else:
            messagebox.showwarning("警告", f"文件夹不存在:\n{output_dir}")
    
    def start_merge(self):
        """开始合并"""
        if not self.files_list:
            messagebox.showwarning("警告", "请先添加要合并的文件！")
            return
        
        # 检查输出目录
        output_dir = self.output_dir_var.get()
        if not output_dir:
            messagebox.showwarning("警告", "请设置输出目录！")
            return
        
        output_path = os.path.join(output_dir, self.filename_var.get())
        
        # 检查文件是否已存在
        if os.path.exists(output_path):
            response = messagebox.askyesno("确认", f"文件已存在:\n{output_path}\n是否覆盖？")
            if not response:
                return
        
        # 在新线程中执行合并
        self.merge_thread = threading.Thread(target=self._merge_files_thread, args=(output_path,))
        self.merge_thread.daemon = True
        self.merge_thread.start()
    
    def _merge_files_thread(self, output_path):
        """合并文件线程"""
        try:
            # 更新UI状态
            self.root.after(0, self._update_merge_status, 0, "准备合并...", True)
            
            # 准备参数
            size_str = self.size_var.get().strip()
            chip_size = None
            if size_str:
                if size_str.startswith('0x') or size_str.startswith('0X'):
                    chip_size = int(size_str, 16)
                else:
                    chip_size = int(size_str)
            
            # 解析填充字节
            fill_str = self.fill_var.get().strip()
            fill_byte = int(fill_str, 16)
            
            # 解析对齐大小
            align_size = int(self.align_var.get())
            
            # 进度回调函数
            def progress_callback(value, message):
                self.root.after(0, self._update_merge_status, value, message, False)
            
            # 执行合并
            success, result = BinFileMerger.merge_files(
                self.files_list,
                output_path,
                chip_size=chip_size,
                fill_byte=fill_byte,
                add_header=self.add_header_var.get(),
                align_size=align_size,
                gap_fill=self.gap_fill_var.get(),
                show_progress=progress_callback
            )
            
            # 更新结果
            self.root.after(0, self._update_merge_result, success, result, output_path)
            
        except Exception as e:
            error_msg = f"合并过程中出错:\n{str(e)}\n\n{traceback.format_exc()}"
            self.root.after(0, self._show_error, error_msg)
    
    def _update_merge_status(self, value, message, disable_button):
        """更新合并状态"""
        self.progress_var.set(value)
        self.progress_label.config(text=message)
        
        if disable_button:
            self.merge_button.config(state=tk.DISABLED, bg='#cccccc')
        else:
            if value >= 100:
                self.merge_button.config(state=tk.NORMAL, bg=self.success_color)
        
        self.status_label.config(text=message)
    
    def _update_merge_result(self, success, result, output_path):
        """更新合并结果"""
        self.progress_var.set(100)
        self.progress_label.config(text="合并完成！")
        self.merge_button.config(state=tk.NORMAL, bg=self.success_color)
        
        # 显示结果
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(1.0, result)
        self.result_text.config(state=tk.DISABLED)
        
        if success:
            self.status_label.config(text=f"合并成功: {os.path.basename(output_path)}")
            # 询问是否打开文件夹
            response = messagebox.askyesno("合并成功", 
                f"文件合并成功！\n\n输出文件: {output_path}\n\n是否打开所在文件夹？")
            if response:
                self.open_output_folder()
        else:
            self.status_label.config(text="合并失败！")
            messagebox.showerror("合并失败", result)
    
    def _show_error(self, error_msg):
        """显示错误信息"""
        self.progress_var.set(0)
        self.progress_label.config(text="合并失败")
        self.merge_button.config(state=tk.NORMAL, bg=self.success_color)
        self.status_label.config(text="合并出错！")
        
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(1.0, error_msg)
        self.result_text.config(state=tk.DISABLED)
        
        messagebox.showerror("错误", "合并过程中发生错误，详情请查看结果面板")
    
    def clear_results(self):
        """清空结果"""
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        self.result_text.config(state=tk.DISABLED)
        self.progress_var.set(0)
        self.progress_label.config(text="等待操作...")
    
    def copy_results(self):
        """复制结果到剪贴板"""
        result = self.result_text.get(1.0, tk.END)
        if result.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(result)
            self.status_label.config(text="结果已复制到剪贴板")
    
    def save_results(self):
        """保存结果到文件"""
        result = self.result_text.get(1.0, tk.END)
        if not result.strip():
            messagebox.showwarning("警告", "没有结果可保存")
            return
        
        file_path = filedialog.asksaveasfilename(
            title="保存结果",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(result)
                self.status_label.config(text=f"结果已保存: {os.path.basename(file_path)}")
                messagebox.showinfo("保存成功", f"结果已保存到:\n{file_path}")
            except Exception as e:
                messagebox.showerror("保存失败", f"无法保存文件:\n{str(e)}")
    
    def save_config(self):
        """保存配置"""
        config = {
            'files': self.files_list,
            'chip': self.chip_var.get(),
            'size': self.size_var.get(),
            'fill': self.fill_var.get(),
            'align': self.align_var.get(),
            'add_header': self.add_header_var.get(),
            'gap_fill': self.gap_fill_var.get(),
            'verify_checksum': self.verify_checksum_var.get(),
            'output_dir': self.output_dir_var.get(),
            'filename': self.filename_var.get()
        }
        
        # 保存到用户目录
        config_dir = os.path.join(os.path.expanduser("~"), ".binmerger")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.json")
        
        try:
            import json
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            self.status_label.config(text="配置已保存")
        except Exception as e:
            messagebox.showerror("保存失败", f"无法保存配置:\n{str(e)}")
    
    def load_config(self):
        """加载配置"""
        config_file = os.path.join(os.path.expanduser("~"), ".binmerger", "config.json")
        if os.path.exists(config_file):
            try:
                import json
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                # 加载文件列表（验证文件是否存在）
                valid_files = []
                for file_path, address in config.get('files', []):
                    if os.path.exists(file_path):
                        valid_files.append((file_path, address))
                    else:
                        # 尝试在相同目录查找
                        file_name = os.path.basename(file_path)
                        current_dir = os.path.dirname(__file__)
                        alt_path = os.path.join(current_dir, file_name)
                        if os.path.exists(alt_path):
                            valid_files.append((alt_path, address))
                
                self.files_list = valid_files
                self.chip_var.set(config.get('chip', 'STM32F103C8T6'))
                self.size_var.set(config.get('size', '0x20000'))
                self.fill_var.set(config.get('fill', '0xFF'))
                self.align_var.set(config.get('align', '4'))
                self.add_header_var.set(config.get('add_header', False))
                self.gap_fill_var.set(config.get('gap_fill', True))
                self.verify_checksum_var.set(config.get('verify_checksum', True))
                self.output_dir_var.set(config.get('output_dir', os.path.join(os.path.expanduser("~"), "Desktop")))
                self.filename_var.set(config.get('filename', 'merged_firmware.bin'))
                
                self.update_file_list()
                self.status_label.config(text="配置已加载")
                
            except Exception as e:
                print(f"加载配置失败: {e}")
    
    def load_config_dialog(self):
        """从对话框加载配置"""
        file_path = filedialog.askopenfilename(
            title="加载配置文件",
            defaultextension=".json",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )
        
        if file_path:
            try:
                import json
                with open(file_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                # 加载文件列表（需要用户确认）
                if 'files' in config:
                    response = messagebox.askyesno("加载文件列表", 
                        f"配置文件包含 {len(config['files'])} 个文件，是否加载？")
                    if response:
                        valid_files = []
                        for file_path, address in config.get('files', []):
                            if os.path.exists(file_path):
                                valid_files.append((file_path, address))
                        
                        self.files_list = valid_files
                
                # 加载其他设置
                if 'chip' in config:
                    self.chip_var.set(config['chip'])
                if 'size' in config:
                    self.size_var.set(config['size'])
                if 'fill' in config:
                    self.fill_var.set(config['fill'])
                if 'align' in config:
                    self.align_var.set(config['align'])
                if 'add_header' in config:
                    self.add_header_var.set(config['add_header'])
                if 'gap_fill' in config:
                    self.gap_fill_var.set(config['gap_fill'])
                
                self.update_file_list()
                self.status_label.config(text=f"配置已从 {os.path.basename(file_path)} 加载")
                
            except Exception as e:
                messagebox.showerror("加载失败", f"无法加载配置文件:\n{str(e)}")
    
    def export_config_json(self):
        """导出配置为JSON"""
        config = {
            'files': self.files_list,
            'chip': self.chip_var.get(),
            'size': self.size_var.get(),
            'fill': self.fill_var.get(),
            'align': self.align_var.get(),
            'add_header': self.add_header_var.get(),
            'gap_fill': self.gap_fill_var.get(),
            'output_dir': self.output_dir_var.get(),
            'filename': self.filename_var.get(),
            'export_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        file_path = filedialog.asksaveasfilename(
            title="导出配置",
            defaultextension=".json",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")],
            initialfile="bin_merger_config.json"
        )
        
        if file_path:
            try:
                import json
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                self.status_label.config(text=f"配置已导出: {os.path.basename(file_path)}")
                messagebox.showinfo("导出成功", f"配置已导出到:\n{file_path}")
            except Exception as e:
                messagebox.showerror("导出失败", f"无法导出配置:\n{str(e)}")
    
    def on_file_select(self, event=None):
        """文件选择事件"""
        self.update_file_info()
    
    def show_file_details(self, file_path, address):
        """显示文件详细信息"""
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            
            file_size = len(data)
            checksum = BinFileMerger.calculate_checksum(data)
            crc32 = BinFileMerger.calculate_crc32(data)
            
            info = f"文件信息:\n"
            info += "=" * 50 + "\n"
            info += f"文件名: {os.path.basename(file_path)}\n"
            info += f"完整路径: {file_path}\n"
            info += f"文件大小: {file_size:,} 字节 (0x{file_size:X})\n"
            info += f"起始地址: 0x{address:08X}\n"
            info += f"结束地址: 0x{address + file_size - 1:08X}\n"
            info += f"校验和: 0x{checksum:02X}\n"
            info += f"CRC32: 0x{crc32:08X}\n\n"
            
            # 显示文件头部信息
            info += "文件头部 (前64字节):\n"
            hex_dump = ""
            ascii_dump = ""
            
            for i in range(min(64, file_size)):
                if i % 16 == 0:
                    if i > 0:
                        info += f"  {ascii_dump}\n"
                    hex_dump = f"{i:04X}: "
                    ascii_dump = ""
                
                byte = data[i]
                hex_dump += f"{byte:02X} "
                
                if 32 <= byte <= 126:
                    ascii_dump += chr(byte)
                else:
                    ascii_dump += "."
            
            # 补全最后一行
            if hex_dump:
                while len(hex_dump) < 60:  # 16*3 + 6 = 54，留有余量
                    hex_dump += " "
                info += f"{hex_dump}  {ascii_dump}\n"
            
            self.file_info_text.config(state=tk.NORMAL)
            self.file_info_text.delete(1.0, tk.END)
            self.file_info_text.insert(1.0, info)
            self.file_info_text.config(state=tk.DISABLED)
            
        except Exception as e:
            self.file_info_text.config(state=tk.NORMAL)
            self.file_info_text.delete(1.0, tk.END)
            self.file_info_text.insert(1.0, f"无法读取文件信息:\n{str(e)}")
            self.file_info_text.config(state=tk.DISABLED)
    
    def show_help(self):
        """显示帮助信息"""
        help_text = """嵌入式二进制文件合并工具 - 使用说明

基本功能:
1. 添加文件: 点击"添加文件"按钮选择要合并的.bin文件
2. 设置地址: 为每个文件设置起始地址
3. 配置参数: 选择芯片型号、设置填充字节等
4. 合并文件: 点击"合并文件"按钮生成合并后的文件

快捷键:
• Ctrl+O: 添加文件
• Ctrl+D: 添加文件夹
• Delete: 删除选中文件
• Ctrl+M: 开始合并
• Ctrl+Q: 退出程序
• F1: 显示帮助

注意事项:
1. 文件地址不能重叠，否则会报错
2. 可以设置填充字节填充文件间的空隙
3. 支持添加自定义文件头
4. 结果文件会显示详细的合并信息

常用地址示例:
• STM32 BootLoader: 0x08000000
• STM32 App: 0x08004000
• ESP32 BootLoader: 0x1000
• ESP32 App: 0x10000

如有问题，请查看结果面板中的错误信息。"""
        
        help_window = tk.Toplevel(self.root)
        help_window.title("帮助 - 使用说明")
        help_window.geometry("600x500")
        help_window.configure(bg=self.bg_color)
        
        # 居中显示
        help_window.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (600 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (500 // 2)
        help_window.geometry(f"+{x}+{y}")
        
        # 帮助文本
        text_widget = scrolledtext.ScrolledText(
            help_window,
            font=('Segoe UI', 10),
            wrap=tk.WORD,
            bg='white',
            fg='black',
            padx=10,
            pady=10
        )
        text_widget.pack(fill="both", expand=True, padx=10, pady=10)
        text_widget.insert(1.0, help_text)
        text_widget.config(state=tk.DISABLED)
        
        # 关闭按钮
        tk.Button(
            help_window,
            text="关闭",
            command=help_window.destroy,
            bg=self.primary_color,
            fg='white',
            font=('Segoe UI', 10),
            padx=20,
            pady=5,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(pady=10)
    
    def show_examples(self):
        """显示使用示例"""
        examples = """使用示例:

示例1: 合并BootLoader和App固件
1. 添加 bootloader.bin，设置地址为 0x08000000
2. 添加 app.bin，设置地址为 0x08004000 (确保地址不重叠)
3. 选择芯片型号: STM32F103C8T6
4. 点击"合并文件"
5. 生成 merged_firmware.bin

示例2: 批量添加多个文件
1. 点击"添加文件夹"选择包含多个.bin文件的文件夹
2. 使用批量设置功能为文件分配连续地址
3. 设置填充字节为 0xFF
4. 开启"填充文件间隙"选项
5. 合并生成单个文件

示例3: 生成带文件头的固件
1. 添加需要合并的文件
2. 勾选"添加文件头"选项
3. 合并后的文件将包含自定义文件头
4. 文件头包含每个文件的信息和校验值

示例4: 检查地址冲突
1. 添加多个文件后
2. 点击菜单: 工具 -> 检查地址冲突
3. 程序会检查是否有地址重叠
4. 如有冲突，会在结果面板显示详细信息

示例5: 生成地址映射表
1. 添加文件并设置地址后
2. 点击菜单: 工具 -> 生成地址映射表
3. 程序会生成详细的地址分布表
4. 便于分析内存布局"""
        
        messagebox.showinfo("使用示例", examples)
    
    def show_about(self):
        """显示关于信息"""
        about_text = f"""嵌入式二进制文件合并工具 v2.0

功能特点:
• 合并多个二进制文件
• 支持地址偏移设置
• 填充文件间空隙
• 添加自定义文件头
• 计算校验和、CRC32
• 支持多种芯片预设
• 批量操作功能
• 地址冲突检查

作者: Embedded Tools Team
版本: 2.0.0
更新日期: 2024-01-01

本工具专为嵌入式开发设计，可用于合并
BootLoader、App、文件系统等固件。

使用中如有问题或建议，请联系开发团队。"""
        
        about_window = tk.Toplevel(self.root)
        about_window.title("关于")
        about_window.geometry("400x350")
        about_window.configure(bg=self.bg_color)
        about_window.resizable(False, False)
        
        # 居中显示
        about_window.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (400 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (350 // 2)
        about_window.geometry(f"+{x}+{y}")
        
        # 图标/标题
        title_frame = tk.Frame(about_window, bg=self.primary_color)
        title_frame.pack(fill="x", pady=(0, 20))
        
        tk.Label(
            title_frame,
            text="嵌入式二进制文件合并工具",
            font=('Segoe UI', 14, 'bold'),
            bg=self.primary_color,
            fg='white'
        ).pack(pady=15)
        
        # 内容
        content_frame = tk.Frame(about_window, bg=self.bg_color, padx=20)
        content_frame.pack(fill="both", expand=True)
        
        # 使用Text控件以便换行
        text_widget = tk.Text(
            content_frame,
            font=('Segoe UI', 10),
            wrap=tk.WORD,
            bg=self.bg_color,
            fg='#333',
            height=12,
            relief=tk.FLAT,
            bd=0
        )
        text_widget.pack(fill="both")
        text_widget.insert(1.0, about_text)
        text_widget.config(state=tk.DISABLED)
        
        # 关闭按钮
        tk.Button(
            about_window,
            text="确定",
            command=about_window.destroy,
            bg=self.primary_color,
            fg='white',
            font=('Segoe UI', 10),
            padx=30,
            pady=8,
            relief=tk.FLAT,
            cursor="hand2"
        ).pack(pady=10)
    
    def check_for_updates(self):
        """检查更新"""
        messagebox.showinfo("检查更新", "当前已是最新版本 v2.0.0")

def main():
    """主函数"""
    try:
        root = tk.Tk()
        app = EmbeddedBinMergerGUI(root)
        
        # 设置关闭事件
        def on_closing():
            # 保存配置
            app.save_config()
            root.destroy()
        
        root.protocol("WM_DELETE_WINDOW", on_closing)
        root.mainloop()
        
    except Exception as e:
        print(f"程序启动失败: {e}")
        traceback.print_exc()
        input("按回车键退出...")

if __name__ == "__main__":
    main()
