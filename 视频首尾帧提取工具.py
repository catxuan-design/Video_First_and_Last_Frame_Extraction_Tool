import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
import threading
import tkinterdnd2
import time
from datetime import datetime
import tempfile
import cv2

class FileProcessingApp:
    def __init__(self, root):
        # 使用传入的root实例
        self.root = root
        self.root.title("视频最后一帧提取工具")
        self.root.geometry("800x600")
        
        # 设置窗口大小可调整
        self.root.resizable(True, True)
        
        # 设置样式
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # 初始化变量
        self.file_queue = []  # 处理队列
        self.is_processing = False
        self.current_file_index = -1
        
        # 结果消息变量
        self.result_message = tk.StringVar(value="")
        self.result_type = tk.StringVar(value="info")  # info, success, error
        
        # 界面状态
        self.interface_state = "drop"  # drop, processing, log
        
        # 截图选项
        self.screenshot_option = tk.StringVar(value="last")  # first, last, both
        
        self.setup_ui()
        self.setup_drag_drop()
        

        
    def setup_ui(self):
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 标题
        self.title_label = ttk.Label(
            main_frame, 
            text="视频首尾帧提取工具", 
            font=("Arial", 16, "bold")
        )
        self.title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))
        
        # 截图选项
        option_frame = ttk.LabelFrame(
            main_frame, 
            text="提取选项", 
            padding="10"
        )
        option_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Radiobutton(
            option_frame, 
            text="仅提取首帧", 
            variable=self.screenshot_option, 
            value="first"
        ).grid(row=0, column=0, padx=10, pady=5, sticky=tk.W)
        
        ttk.Radiobutton(
            option_frame, 
            text="仅提取尾帧", 
            variable=self.screenshot_option, 
            value="last"
        ).grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Radiobutton(
            option_frame, 
            text="同时提取首尾帧", 
            variable=self.screenshot_option, 
            value="both"
        ).grid(row=0, column=2, padx=10, pady=5, sticky=tk.W)
        
        # 拖放区域（初始状态）
        self.drop_frame = ttk.LabelFrame(
            main_frame, 
            text="请拖拽文件至此处", 
            padding="40",
            relief="groove",
            borderwidth=2
        )
        self.drop_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 20))
        
        # 拖放提示标签
        self.drop_label = ttk.Label(
            self.drop_frame, 
            text="拖拽视频文件到这里\n\n支持多个文件同时拖拽", 
            font=("Arial", 14),
            foreground="gray",
            justify=tk.CENTER,
            padding=(40, 40)
        )
        self.drop_label.pack(expand=True, fill=tk.BOTH)
        
        # 处理队列和日志区域（初始隐藏）
        self.processing_frame = ttk.LabelFrame(
            main_frame, 
            text="处理队列", 
            padding="10"
        )
        # 初始隐藏
        self.processing_frame.grid_remove()
        
        # 队列列表
        self.queue_frame = ttk.Frame(self.processing_frame)
        self.queue_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # 队列列表滚动条
        queue_scrollbar = ttk.Scrollbar(self.queue_frame, orient=tk.VERTICAL)
        queue_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 队列列表树
        self.queue_tree = ttk.Treeview(
            self.queue_frame, 
            columns=("name", "status", "progress"),
            show="headings",
            yscrollcommand=queue_scrollbar.set
        )
        self.queue_tree.heading("name", text="文件名")
        self.queue_tree.heading("status", text="状态")
        self.queue_tree.heading("progress", text="进度")
        self.queue_tree.column("name", width=300)
        self.queue_tree.column("status", width=100)
        self.queue_tree.column("progress", width=100)
        self.queue_tree.pack(fill=tk.BOTH, expand=True)
        queue_scrollbar.config(command=self.queue_tree.yview)
        
        # 队列控制按钮
        queue_control_frame = ttk.Frame(self.processing_frame)
        queue_control_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.add_files_button = ttk.Button(
            queue_control_frame, 
            text="添加更多文件", 
            command=self.add_files
        )
        self.add_files_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.clear_queue_button = ttk.Button(
            queue_control_frame, 
            text="清空队列", 
            command=self.clear_queue
        )
        self.clear_queue_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.start_processing_button = ttk.Button(
            queue_control_frame, 
            text="开始处理", 
            command=self.start_processing
        )
        self.start_processing_button.pack(side=tk.RIGHT)
        
        # 日志区域
        self.log_frame = ttk.LabelFrame(
            main_frame, 
            text="处理日志", 
            padding="10"
        )
        # 初始隐藏
        self.log_frame.grid_remove()
        

        
        # 日志文本
        log_scrollbar = ttk.Scrollbar(self.log_frame, orient=tk.VERTICAL)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.log_text = tk.Text(
            self.log_frame, 
            height=12, 
            state=tk.DISABLED,
            wrap=tk.WORD,
            font=("Consolas", 10),
            yscrollcommand=log_scrollbar.set
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        log_scrollbar.config(command=self.log_text.yview)
        
        # 进度条
        self.progress_var = tk.StringVar(value="就绪")
        self.progress_label = ttk.Label(
            main_frame, 
            textvariable=self.progress_var,
            font=("Arial", 10)
        )
        # 初始隐藏
        self.progress_label.grid_remove()
        
        self.progress_bar = ttk.Progressbar(
            main_frame, 
            mode='indeterminate',
            length=400
        )
        # 初始隐藏
        self.progress_bar.grid_remove()
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)  # 处理队列区域
        main_frame.rowconfigure(3, weight=2)  # 日志区域
        
        # 绑定窗口大小变化事件
        self.root.bind("<Configure>", self.on_window_resize)
        
    def on_window_resize(self, event):
        """窗口大小变化时的处理"""
        pass
        
    def setup_drag_drop(self):
        """设置拖放功能"""
        # 注册拖放区域
        self.drop_frame.drop_target_register(tkinterdnd2.DND_FILES)
        self.drop_frame.dnd_bind('<<Drop>>', self.on_drop)
        self.drop_frame.dnd_bind('<<DragEnter>>', self.on_drag_enter)
        self.drop_frame.dnd_bind('<<DragLeave>>', self.on_drag_leave)
        
        # 绑定拖放事件到主窗口
        self.root.drop_target_register(tkinterdnd2.DND_FILES)
        self.root.dnd_bind('<<Drop>>', self.on_drop_global)
        
    def on_drag_enter(self, event):
        """鼠标进入拖放区域时的视觉反馈"""
        self.drop_frame.configure(relief="sunken", borderwidth=3)
        self.drop_label.configure(foreground="blue")
        
    def on_drag_leave(self, event):
        """鼠标离开拖放区域时的视觉反馈"""
        self.drop_frame.configure(relief="groove", borderwidth=2)
        self.drop_label.configure(foreground="gray")
        
    def on_drop(self, event):
        """处理拖放事件"""
        # 恢复拖放区域样式
        self.drop_frame.configure(relief="groove", borderwidth=2)
        self.drop_label.configure(foreground="gray")
        
        # 获取拖放的文件路径
        files = self.root.tk.splitlist(event.data)
        if files:
            self.add_files_to_queue(files)
    
    def on_drop_global(self, event):
        """全局拖放事件处理"""
        # 获取拖放的文件路径
        files = self.root.tk.splitlist(event.data)
        if files:
            self.add_files_to_queue(files)
        
    def add_files(self):
        """通过文件对话框添加文件"""
        file_paths = filedialog.askopenfilenames(
            title="选择视频文件",
            filetypes=[
                ("视频文件", "*.mp4 *.avi *.mov *.mkv *.wmv *.flv *.m4v *.3gp *.webm *.mpg *.mpeg *.ts *.mts *.m2ts"),
                ("所有文件", "*.*")
            ]
        )
        
        if file_paths:
            self.add_files_to_queue(file_paths)
            
    def add_files_to_queue(self, file_paths):
        """添加文件到处理队列"""
        # 过滤并验证文件
        valid_files = []
        for file_path in file_paths:
            if os.path.isfile(file_path):
                # 检查文件扩展名
                ext = os.path.splitext(file_path)[1].lower()
                if ext in ['.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv', '.m4v', '.3gp', '.webm', '.mpg', '.mpeg', '.ts', '.mts', '.m2ts']:
                    valid_files.append(file_path)
                else:
                    self.add_log(f"跳过非视频文件: {os.path.basename(file_path)}", "warning")
            else:
                self.add_log(f"跳过无效文件: {file_path}", "error")
        
        if valid_files:
            # 添加到队列
            for file_path in valid_files:
                file_name = os.path.basename(file_path)
                self.file_queue.append({
                    'path': file_path,
                    'name': file_name,
                    'status': '等待',
                    'progress': '0%'
                })
                
                # 添加到队列树
                self.queue_tree.insert(
                    '', 
                    tk.END, 
                    values=(file_name, '等待', '0%')
                )
            
            # 切换到处理状态
            self.switch_to_processing_state()
            
            # 自动开始处理
            if not self.is_processing:
                self.start_processing()
        
    def switch_to_processing_state(self):
        """切换到处理状态界面"""
        # 隐藏拖放区域
        self.drop_frame.grid_remove()
        
        # 显示处理队列和日志区域
        self.processing_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        self.log_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        self.progress_label.grid(row=4, column=0, columnspan=2, pady=(0, 5))
        self.progress_bar.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        

        
        # 更新界面状态
        self.interface_state = "processing"
        
    def switch_to_drop_state(self):
        """切换回拖放状态界面"""
        # 隐藏处理队列和日志区域
        self.processing_frame.grid_remove()
        self.log_frame.grid_remove()
        self.progress_label.grid_remove()
        self.progress_bar.grid_remove()
        
        # 显示拖放区域
        self.drop_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 20))
        
        # 更新界面状态
        self.interface_state = "drop"
        

        
    def clear_queue(self):
        """清空处理队列"""
        # 清空队列列表
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        
        # 清空队列
        self.file_queue = []
        
        # 切换回拖放状态
        self.switch_to_drop_state()
        
    def start_processing(self):
        """开始处理队列中的文件"""
        if not self.file_queue or self.is_processing:
            return
            

            
        self.is_processing = True
        self.current_file_index = 0
        self.progress_bar.start()
        
        # 禁用控制按钮
        self.add_files_button.config(state=tk.DISABLED)
        self.clear_queue_button.config(state=tk.DISABLED)
        self.start_processing_button.config(state=tk.DISABLED)
        
        # 开始处理线程
        thread = threading.Thread(target=self.process_queue)
        thread.daemon = True
        thread.start()
        
    def process_queue(self):
        """处理队列中的文件"""
        while self.current_file_index < len(self.file_queue):
            current_file = self.file_queue[self.current_file_index]
            file_path = current_file['path']
            file_name = current_file['name']
            
            # 更新状态
            self.update_file_status(self.current_file_index, '处理中', '处理中...')
            self.progress_var.set(f"正在处理: {file_name}")
            self.add_log(f"开始处理: {file_name}", "info")
            
            # 获取提取选项
            option = self.screenshot_option.get()
            # 处理文件
            success = self.extract_frames(file_path, option)
            
            # 更新状态
            if success:
                self.update_file_status(self.current_file_index, '完成', '100%')
                self.add_log(f"处理完成: {file_name}", "success")
            else:
                self.update_file_status(self.current_file_index, '失败', '错误')
                self.add_log(f"处理失败: {file_name}", "error")
            
            # 处理下一个文件
            self.current_file_index += 1
        
        # 处理完成
        self.is_processing = False
        self.progress_bar.stop()
        self.progress_var.set("处理完成")
        
        # 启用控制按钮
        self.root.after(0, lambda: self.add_files_button.config(state=tk.NORMAL))
        self.root.after(0, lambda: self.clear_queue_button.config(state=tk.NORMAL))
        self.root.after(0, lambda: self.start_processing_button.config(state=tk.NORMAL))
        
    def update_file_status(self, index, status, progress):
        """更新文件状态"""
        # 更新队列数据
        if 0 <= index < len(self.file_queue):
            self.file_queue[index]['status'] = status
            self.file_queue[index]['progress'] = progress
            
            # 更新队列树
            item = self.queue_tree.get_children()[index]
            self.queue_tree.item(
                item, 
                values=(self.file_queue[index]['name'], status, progress)
            )
    
    def extract_frames(self, video_path, option):
        """
        提取视频的首帧、尾帧或两者
        :param video_path: 视频文件路径
        :param option: 提取选项 (first, last, both)
        """
        # 检查输入文件是否存在
        if not os.path.exists(video_path):
            self.add_log(f"错误：文件不存在: {video_path}", "error")
            return False

        # 获取输入文件信息
        input_path = Path(video_path)
        output_dir = input_path.parent

        self.add_log(f"输入：{video_path}", "info")
        self.add_log(f"输出目录：{output_dir}", "info")
        self.add_log(f"选择的提取选项：{option}", "info")

        try:
            # 使用OpenCV打开视频文件
            self.add_log("正在打开视频文件...", "info")
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                self.add_log("错误：无法打开视频文件", "error")
                return False
            
            self.add_log("视频文件打开成功", "info")
            
            success = True
            
            # 提取首帧
            if option in ["first", "both"]:
                self.add_log("正在提取首帧...", "info")
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = cap.read()
                if ret:
                    self.add_log("首帧读取成功", "info")
                    # 保持原文件名，只替换可能导致问题的字符
                    safe_stem = input_path.stem
                    # 替换可能导致问题的字符
                    for char in ['?', ':', '*', '"', '<', '>', '|', '\\', '/']:
                        safe_stem = safe_stem.replace(char, '_')
                    output_name = f"{safe_stem}_first.png"
                    output_path = output_dir / output_name
                    output_path_str = str(output_path)
                    self.add_log(f"首帧保存路径：{output_path_str}", "info")
                    self.add_log(f"输出目录是否存在：{os.path.exists(output_dir)}", "info")
                    self.add_log(f"输出目录是否可写：{os.access(output_dir, os.W_OK)}", "info")
                    self.add_log(f"路径长度：{len(output_path_str)}", "info")
                    try:
                        # 尝试保存图片
                        write_success = cv2.imwrite(output_path_str, frame)
                        self.add_log(f"首帧保存结果：{write_success}", "info")
                        if write_success:
                            self.add_log(f"首帧已保存至: {output_path_str}", "success")
                            self.add_log(f"首帧文件是否存在：{os.path.exists(output_path_str)}", "success")
                        else:
                            # 如果保存失败，尝试使用另一种方式
                            self.add_log("尝试使用备用方式保存首帧...", "info")
                            # 尝试使用numpy和PIL保存
                            try:
                                import numpy as np
                                from PIL import Image
                                # 将OpenCV格式转换为PIL格式
                                img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                                img.save(output_path_str)
                                self.add_log(f"首帧已通过备用方式保存至: {output_path_str}", "success")
                                write_success = True
                            except Exception as e:
                                self.add_log(f"备用方式保存首帧失败：{str(e)}", "error")
                                # 如果仍然失败，尝试使用更简短的文件名
                                self.add_log("尝试使用简短文件名保存首帧...", "info")
                                try:
                                    # 使用原始文件名的前50个字符
                                    short_stem = safe_stem[:50]
                                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                                    short_output_name = f"{short_stem}_{timestamp}_first.png"
                                    short_output_path = output_dir / short_output_name
                                    short_output_path_str = str(short_output_path)
                                    self.add_log(f"简短首帧保存路径：{short_output_path_str}", "info")
                                    write_success = cv2.imwrite(short_output_path_str, frame)
                                    if write_success:
                                        self.add_log(f"首帧已通过简短文件名保存至: {short_output_path_str}", "success")
                                    else:
                                        # 尝试使用PIL保存
                                        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                                        img.save(short_output_path_str)
                                        self.add_log(f"首帧已通过备用方式和简短文件名保存至: {short_output_path_str}", "success")
                                        write_success = True
                                except Exception as e:
                                    self.add_log(f"简短文件名保存首帧失败：{str(e)}", "error")
                                    success = False
                    except Exception as e:
                        self.add_log(f"保存首帧时发生异常：{str(e)}", "error")
                        success = False
                else:
                    self.add_log("错误：无法读取首帧", "error")
                    success = False
            
            # 提取尾帧
            if option in ["last", "both"]:
                self.add_log("正在提取尾帧...", "info")
                # 获取视频总帧数
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                self.add_log(f"视频总帧数：{total_frames}", "info")
                if total_frames > 0:
                    # 设置到最后一帧
                    cap.set(cv2.CAP_PROP_POS_FRAMES, total_frames - 1)
                    ret, frame = cap.read()
                    if ret:
                        self.add_log("尾帧读取成功", "info")
                        # 保持原文件名，只替换可能导致问题的字符
                        safe_stem = input_path.stem
                        # 替换可能导致问题的字符
                        for char in ['?', ':', '*', '"', '<', '>', '|', '\\', '/']:
                            safe_stem = safe_stem.replace(char, '_')
                        output_name = f"{safe_stem}_last.png"
                        output_path = output_dir / output_name
                        output_path_str = str(output_path)
                        self.add_log(f"尾帧保存路径：{output_path_str}", "info")
                        self.add_log(f"输出目录是否存在：{os.path.exists(output_dir)}", "info")
                        self.add_log(f"输出目录是否可写：{os.access(output_dir, os.W_OK)}", "info")
                        self.add_log(f"路径长度：{len(output_path_str)}", "info")
                        try:
                            # 尝试保存图片
                            write_success = cv2.imwrite(output_path_str, frame)
                            self.add_log(f"尾帧保存结果：{write_success}", "info")
                            if write_success:
                                self.add_log(f"尾帧已保存至: {output_path_str}", "success")
                                self.add_log(f"尾帧文件是否存在：{os.path.exists(output_path_str)}", "success")
                            else:
                                # 如果保存失败，尝试使用另一种方式
                                self.add_log("尝试使用备用方式保存尾帧...", "info")
                                # 尝试使用numpy和PIL保存
                                try:
                                    import numpy as np
                                    from PIL import Image
                                    # 将OpenCV格式转换为PIL格式
                                    img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                                    img.save(output_path_str)
                                    self.add_log(f"尾帧已通过备用方式保存至: {output_path_str}", "success")
                                    write_success = True
                                except Exception as e:
                                    self.add_log(f"备用方式保存尾帧失败：{str(e)}", "error")
                                    # 如果仍然失败，尝试使用更简短的文件名
                                    self.add_log("尝试使用简短文件名保存尾帧...", "info")
                                    try:
                                        # 使用原始文件名的前50个字符
                                        short_stem = safe_stem[:50]
                                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                                        short_output_name = f"{short_stem}_{timestamp}_last.png"
                                        short_output_path = output_dir / short_output_name
                                        short_output_path_str = str(short_output_path)
                                        self.add_log(f"简短尾帧保存路径：{short_output_path_str}", "info")
                                        write_success = cv2.imwrite(short_output_path_str, frame)
                                        if write_success:
                                            self.add_log(f"尾帧已通过简短文件名保存至: {short_output_path_str}", "success")
                                        else:
                                            # 尝试使用PIL保存
                                            img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                                            img.save(short_output_path_str)
                                            self.add_log(f"尾帧已通过备用方式和简短文件名保存至: {short_output_path_str}", "success")
                                            write_success = True
                                    except Exception as e:
                                        self.add_log(f"简短文件名保存尾帧失败：{str(e)}", "error")
                                        success = False
                        except Exception as e:
                            self.add_log(f"保存尾帧时发生异常：{str(e)}", "error")
                            success = False
                    else:
                        self.add_log("错误：无法读取尾帧", "error")
                        success = False
                else:
                    self.add_log("错误：无法获取视频帧数", "error")
                    success = False
            
            # 释放资源
            cap.release()
            self.add_log("视频资源已释放", "info")
            
            return success
            
        except Exception as e:
            self.add_log(f"发生错误：{str(e)}", "error")
            import traceback
            self.add_log(f"错误详情：{traceback.format_exc()}", "error")
            return False
    
    def add_log(self, message, level="info"):
        """添加日志"""
        def update_log():
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_entry = f"[{timestamp}] [{level.upper()}] {message}"
            
            # 更新日志文本
            self.log_text.config(state=tk.NORMAL)
            
            # 根据日志级别设置颜色
            if level == "error":
                self.log_text.tag_config("error", foreground="red")
                self.log_text.insert(tk.END, log_entry + "\n", "error")
            elif level == "success":
                self.log_text.tag_config("success", foreground="green")
                self.log_text.insert(tk.END, log_entry + "\n", "success")
            elif level == "warning":
                self.log_text.tag_config("warning", foreground="orange")
                self.log_text.insert(tk.END, log_entry + "\n", "warning")
            else:
                self.log_text.insert(tk.END, log_entry + "\n")
            
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)
        
        # 使用after在主线程中更新日志
        self.root.after(0, update_log)
    



def main():
    # 创建tkinterdnd2根窗口
    root = tkinterdnd2.Tk()
    
    # 创建应用实例，传入root
    app = FileProcessingApp(root)
    
    # 设置窗口图标（如果有的话）
    try:
        root.iconbitmap('icon.ico')  # 如果有图标文件的话
    except:
        pass  # 忽略图标加载错误
    
    # 居中显示窗口
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    root.mainloop()

if __name__ == "__main__":
    main()