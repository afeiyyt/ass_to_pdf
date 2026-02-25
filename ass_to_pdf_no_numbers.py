#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASS字幕文件解析器 - 无序号版
生成两栏布局PDF文件，英文在左，中文在右，自定义字体
"""

import os
import re
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors


class ASSParser:
    def __init__(self):
        self.dialogues = []

    def parse_ass_file(self, file_path):
        """解析.ass文件，提取Dialogue行的中英文字幕"""
        dialogues = []

        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                lines = file.readlines()

            in_events_section = False

            for line in lines:
                line = line.strip()

                # 检查是否进入Events部分
                if line.startswith('[Events]'):
                    in_events_section = True
                    continue

                # 如果不在Events部分，跳过
                if not in_events_section:
                    continue

                # 跳过Format行
                if line.startswith('Format:'):
                    continue

                # 处理Dialogue行
                if line.startswith('Dialogue:'):
                    # 提取文本内容（最后一个逗号后的部分）
                    parts = line.split(',', 9)  # 分割前9个逗号
                    if len(parts) >= 10:
                        text_content = parts[9].strip()

                        # 解析中英文文本
                        chinese_text, english_text = self.extract_bilingual_text(
                            text_content)

                        if chinese_text or english_text:
                            dialogues.append({
                                'chinese': chinese_text,
                                'english': english_text
                            })

            self.dialogues = dialogues
            return dialogues

        except Exception as e:
            print(f"解析文件 {file_path} 时出错: {e}")
            return []

    def extract_bilingual_text(self, text):
        """从文本内容中提取中英文双语内容"""
        # 清理文本中的格式标签
        text = self.clean_formatting_tags(text)

        # 分割中英文（通常中文在前，英文在后，用\N分隔）
        parts = text.split('\\N', 1)

        if len(parts) == 2:
            # 有明确的分隔符
            chinese_text = parts[0].strip()
            english_text = parts[1].strip()
        else:
            # 没有分隔符，尝试智能分割
            chinese_text, english_text = self.split_chinese_english(text)

        return chinese_text, english_text

    def clean_formatting_tags(self, text):
        """清理文本中的ASS格式标签"""
        # 移除常见的格式标签：{\fn字体名}, {\fs字号}, {\c&H颜色代码}等
        text = re.sub(r'\{\\fn[^}]*\}', '', text)  # 字体标签
        text = re.sub(r'\{\\fs[^}]*\}', '', text)  # 字号标签
        text = re.sub(r'\{\\c&H[^}]*\}', '', text)  # 颜色标签
        text = re.sub(r'\{[^}]*\}', '', text)  # 移除所有花括号内容

        # 清理多余的空格
        text = re.sub(r'\s+', ' ', text).strip()

        return text

    def split_chinese_english(self, text):
        """智能分割中英文混合文本"""
        # 简单的基于字符类型的分割
        chinese_chars = []
        english_chars = []

        in_chinese = True

        for char in text:
            # 判断字符类型（简单方法）
            if '\u4e00' <= char <= '\u9fff':  # 中文字符范围
                chinese_chars.append(char)
                in_chinese = True
            elif char.isalpha() or char in " .,!?;:'\"-()":  # 英文字符和标点
                if in_chinese and english_chars:
                    # 如果之前是中文但现在有英文内容，可能是分隔点
                    pass
                english_chars.append(char)
                in_chinese = False
            else:
                # 其他字符（数字、特殊符号等）
                if in_chinese:
                    chinese_chars.append(char)
                else:
                    english_chars.append(char)

        chinese_text = ''.join(chinese_chars).strip()
        english_text = ''.join(english_chars).strip()

        return chinese_text, english_text


class PDFGenerator:
    def __init__(self):
        self.register_fonts()
        self.setup_styles()

    def register_fonts(self):
        """注册自定义字体"""
        try:
            # 注册Times New Roman
            pdfmetrics.registerFont(TTFont('Times-Roman', 'times.ttf'))
        except:
            print("警告: Times New Roman字体未找到，使用默认字体")

        try:
            # 注册楷体
            pdfmetrics.registerFont(TTFont('KaiTi', 'simkai.ttf'))
        except:
            print("警告: 楷体字体未找到，使用默认字体")

    def setup_styles(self):
        """设置样式"""
        self.styles = getSampleStyleSheet()

        # 英文样式
        self.english_style = ParagraphStyle(
            'EnglishStyle',
            parent=self.styles['Normal'],
            fontName='Times-Roman',
            fontSize=14,
            leading=18,  # 行距
            wordWrap='LTR',
            spaceAfter=0,
            leftIndent=0,
            rightIndent=0
        )

        # 中文样式
        self.chinese_style = ParagraphStyle(
            'ChineseStyle',
            parent=self.styles['Normal'],
            fontName='KaiTi',
            fontSize=14,
            leading=18,
            wordWrap='LTR',
            spaceAfter=0,
            leftIndent=0,
            rightIndent=0
        )

    def generate_pdf(self, dialogues, output_path):
        """使用表格实现完美对齐（无边框版）"""
        try:
            # 创建文档模板
            doc = SimpleDocTemplate(
                output_path,
                pagesize=A4,
                leftMargin=5*mm,
                rightMargin=5*mm,
                topMargin=5*mm,
                bottomMargin=5*mm
            )

            # 计算列宽
            total_width = doc.width
            col_width = total_width / 2 - 10*mm

            # 构建内容
            story = []

            for i, dialogue in enumerate(dialogues):
                english_text = dialogue.get('english', '').strip()
                chinese_text = dialogue.get('chinese', '').strip()

                # 创建段落内容
                english_para = self.process_dialogue_text_eng(
                    english_text, self.english_style)
                chinese_para = self.process_dialogue_text_chi(
                    chinese_text, self.chinese_style)

                # 创建表格行
                data = [[english_para, chinese_para]]

                # 创建表格
                table = Table(data, colWidths=[col_width, col_width])

                # 设置表格样式 - 关键修改：边框透明
                table.setStyle(TableStyle([
                    # 垂直对齐
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    # 边框透明（关键设置）
                    ('GRID', (0, 0), (-1, -1), 0, colors.transparent),  # 设置为透明
                    ('BOX', (0, 0), (-1, -1), 0, colors.transparent),   # 外边框透明
                    # 内边距
                    ('LEFTPADDING', (0, 0), (0, 0), 5),   # 左栏左边距
                    ('RIGHTPADDING', (0, 0), (0, 0), 5),  # 左栏右边距（间距）
                    ('LEFTPADDING', (1, 0), (1, 0), 5),  # 右栏左边距（间距）
                    ('RIGHTPADDING', (1, 0), (1, 0), 5),  # 右栏右边距
                    # 底部间距
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ]))

                story.append(table)

                # 添加分隔线（可选）
                if i < len(dialogues) - 1:
                    story.append(Spacer(1, 4))

            # 构建文档
            doc.build(story)
            return True

        except Exception as e:
            print(f"生成PDF时出错: {e}")
            return False

    def process_dialogue_text_chi(self, text, style):
        """处理对话文本，将-符号开头的行单独分行"""
        if not text:
            return Paragraph('', style)

        # 如果文本包含-符号（表示对话）
        if '-' in text:
            # 按行分割
            processed_lines = []

            # 使用正则表达式分割，但保留-符号
            parts = re.split(r'(?=-)', text)  # 在-前分割
            for part in parts:
                part = part.strip()
                if part:
                    processed_lines.append(part)

            # 用HTML换行符连接
            processed_text = '<br/>'.join(processed_lines)
            return Paragraph(processed_text, style)
        else:
            # 普通文本
            return Paragraph(text, style)

    def process_dialogue_text_eng(self, text, style):
        """处理对话文本，将-符号开头的行单独分行"""
        if not text:
            return Paragraph('', style)

        # 如果文本包含-符号（表示对话）
        if '-' in text:
            # 按行分割
            processed_lines = []

            # 使用正则表达式分割，但保留-符号
            parts = re.split(r'(?=-\s)', text)  # 在-\s前分割
            for part in parts:
                part = part.strip()
                if part:
                    processed_lines.append(part)

            # 用HTML换行符连接
            processed_text = '<br/>'.join(processed_lines)
            return Paragraph(processed_text, style)
        else:
            # 普通文本
            return Paragraph(text, style)


def main():
    # 创建pdf文件夹
    pdf_dir = os.path.join(os.path.dirname(__file__), 'pdf')
    os.makedirs(pdf_dir, exist_ok=True)

    # 查找ass文件
    ass_dir = os.path.join(os.path.dirname(__file__), 'ass')

    if not os.path.exists(ass_dir):
        print(f"错误: 找不到ass文件夹: {ass_dir}")
        return

    # 获取所有.ass文件
    ass_files = [f for f in os.listdir(ass_dir) if f.endswith('.ass')]

    if not ass_files:
        print("错误: 在ass文件夹中找不到.ass文件")
        return

    print(f"找到 {len(ass_files)} 个.ass文件")

    # 创建解析器和生成器
    parser = ASSParser()
    pdf_gen = PDFGenerator()

    # 处理所有文件
    for ass_file in ass_files:
        print(f"\n正在处理文件: {ass_file}")

        file_path = os.path.join(ass_dir, ass_file)

        # 解析文件
        dialogues = parser.parse_ass_file(file_path)

        if not dialogues:
            print(f"  跳过 {ass_file} (无法解析或没有Dialogue内容)")
            continue

        print(f"  成功解析 {len(dialogues)} 个对话")

        # 生成PDF文件
        output_filename = ass_file.replace('.ass', '.pdf')
        output_path = os.path.join(pdf_dir, output_filename)

        success = pdf_gen.generate_pdf(dialogues, output_path)

        if success:
            print(f"  PDF已保存: {output_path}")
        else:
            print(f"  PDF生成失败: {ass_file}")

    print(f"\n所有文件处理完成!")
    print(f"PDF文件保存在: {pdf_dir}")


if __name__ == "__main__":
    main()
