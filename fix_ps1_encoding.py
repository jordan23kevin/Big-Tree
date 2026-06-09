#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import os
import shutil

def fix_ps1_encoding(input_path, output_dir=None):
    """
    修复 PowerShell ps1 文件编码问题：转为 UTF-8 BOM
    同时复制到无中文路径（如果需要）
    """
    # 读取原始文件内容
    with open(input_path, 'rb') as f:
        raw_bytes = f.read()
    
    # 尝试检测并解码为utf-8
    try:
        content = raw_bytes.decode('utf-8')
    except UnicodeDecodeError:
        # 如果不是utf-8，尝试gbk解码
        content = raw_bytes.decode('gbk')
    
    # 转为带BOM的UTF-8字节
    bom = b'\xef\xbb\xbf'
    output_bytes = bom + content.encode('utf-8')
    
    # 输出路径处理
    if output_dir is None:
        # 直接覆盖原文件
        output_path = input_path
    else:
        # 复制到无中文输出目录
        filename = os.path.basename(input_path)
        # 处理文件名里的中文（替换掉或者保留，只保证路径无中文）
        output_path = os.path.join(output_dir, filename)
    
    # 写入文件
    with open(output_path, 'wb') as f:
        f.write(output_bytes)
    
    print(f"✅ 修复完成: {output_path}")
    print(f"   已转为 UTF-8 BOM 编码，PowerShell 不会再吃代码/吃引号了")
    return output_path

def create_cmd_wrapper(ps1_path):
    """创建 cmd 批处理启动脚本，用 cmd 调用 powershell 避免环境问题"""
    cmd_path = os.path.splitext(ps1_path)[0] + '.cmd'
    # 转成绝对路径，避免中文问题
    ps1_abs = os.path.abspath(ps1_path)
    cmd_content = f'@echo off\npowershell -ExecutionPolicy Bypass -File "{ps1_abs}"\npause\n'
    with open(cmd_path, 'w', encoding='gbk') as f:
        f.write(cmd_content)
    print(f"✅ 已创建 CMD 启动包装: {cmd_path}")
    return cmd_path

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python fix_ps1.py 你的脚本.ps1 [输出目录(可选，无中文)]")
        print("示例: python fix_ps1.py D:\中文路径\my_script.ps1 C:\temp\scripts")
        sys.exit(1)
    
    input_ps1 = sys.argv[1]
    if not os.path.exists(input_ps1):
        print(f"❌ 文件不存在: {input_ps1}")
        sys.exit(1)
    
    output_dir = None
    if len(sys.argv) >= 3:
        output_dir = sys.argv[2]
        os.makedirs(output_dir, exist_ok=True)
    
    fixed_path = fix_ps1_encoding(input_ps1, output_dir)
    # 自动创建cmd包装
    create_cmd_wrapper(fixed_path)
