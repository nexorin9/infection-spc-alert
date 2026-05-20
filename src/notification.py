"""
院感指标SPC告警系统 - 邮件通知模块
实现告警邮件发送功能（SMTP），支持配置收件人列表、邮件模板
"""

import os
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class EmailNotifier:
    """邮件通知器"""

    def __init__(self, smtp_config: Optional[Dict[str, Any]] = None):
        """
        初始化邮件通知器

        Args:
            smtp_config: SMTP配置字典，包含 host, port, username, password, from_addr, use_tls
        """
        self.smtp_config = smtp_config or {}

    def load_smtp_config(self, config_path: str = ".env") -> Dict[str, Any]:
        """
        从环境变量或配置文件加载SMTP配置

        Args:
            config_path: 配置文件路径（.env.example 或 .env）

        Returns:
            SMTP配置字典
        """
        # 尝试从环境变量加载
        config = {
            'host': os.getenv('SMTP_HOST', 'smtp.example.com'),
            'port': int(os.getenv('SMTP_PORT', '587')),
            'username': os.getenv('SMTP_USERNAME', ''),
            'password': os.getenv('SMTP_PASSWORD', ''),
            'from_addr': os.getenv('SMTP_FROM', 'noreply@example.com'),
            'use_tls': os.getenv('SMTP_USE_TLS', 'true').lower() == 'true',
        }
        return config

    def load_recipients(self, config_path: str = "data/config.yaml") -> List[str]:
        """
        从配置加载收件人列表

        Args:
            config_path: 配置文件路径

        Returns:
            收件人邮箱列表
        """
        # 尝试从环境变量加载
        recipients_str = os.getenv('ALERT_RECIPIENTS', '')
        if recipients_str:
            return [r.strip() for r in recipients_str.split(',') if r.strip()]

        # 默认返回空列表
        return []

    def send_alert_email(self, alerts: List, smtp_config: Optional[Dict[str, Any]] = None,
                        recipients: Optional[List[str]] = None,
                        report_attachment: Optional[str] = None) -> bool:
        """
        发送告警邮件

        Args:
            alerts: 告警列表
            smtp_config: SMTP配置
            recipients: 收件人列表
            report_attachment: 告警报告附件路径（CSV）

        Returns:
            是否发送成功
        """
        config = smtp_config or self.load_smtp_config()
        to_addrs = recipients or self.load_recipients()

        if not to_addrs:
            print("警告: 没有配置收件人，跳过发送邮件")
            return False

        if not config.get('username') or not config.get('password'):
            print("警告: SMTP用户名或密码未配置，跳过发送邮件")
            return False

        try:
            # 创建邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"【院感告警】{len(alerts)}条告警待处理 - {datetime.now().strftime('%Y-%m-%d')}"
            msg['From'] = config.get('from_addr', 'noreply@example.com')
            msg['To'] = ', '.join(to_addrs)

            # 生成邮件正文
            text_content = self._generate_email_text(alerts)
            html_content = self._generate_email_html(alerts)

            msg.attach(MIMEText(text_content, 'plain', 'utf-8'))
            msg.attach(MIMEText(html_content, 'html', 'utf-8'))

            # 添加附件
            if report_attachment and Path(report_attachment).exists():
                with open(report_attachment, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    filename = Path(report_attachment).name
                    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
                    msg.attach(part)

            # 发送邮件
            host = config.get('host', 'smtp.example.com')
            port = config.get('port', 587)
            username = config.get('username')
            password = config.get('password')
            use_tls = config.get('use_tls', True)

            with smtplib.SMTP(host, port, timeout=30) as server:
                if use_tls:
                    server.starttls()
                server.login(username, password)
                server.sendmail(msg['From'], to_addrs, msg.as_string())

            print(f"邮件已发送至: {', '.join(to_addrs)}")
            return True

        except smtplib.SMTPAuthenticationError:
            print("错误: SMTP认证失败，请检查用户名和密码")
            return False
        except smtplib.SMTPException as e:
            print(f"错误: SMTP发送失败: {e}")
            return False
        except Exception as e:
            print(f"错误: 发送邮件时发生异常: {e}")
            return False

    def _generate_email_text(self, alerts: List) -> str:
        """
        生成纯文本邮件内容

        Args:
            alerts: 告警列表

        Returns:
            邮件正文文本
        """
        lines = [
            "院感指标SPC告警通知",
            "=" * 40,
            f"检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"告警总数: {len(alerts)} 条",
            "",
        ]

        # 按级别分组统计
        critical_count = sum(1 for a in alerts if a.level.value == 'critical')
        warning_count = sum(1 for a in alerts if a.level.value == 'warning')
        info_count = sum(1 for a in alerts if a.level.value == 'info')

        lines.append("告警汇总:")
        lines.append(f"  - 严重(Critical): {critical_count} 条")
        lines.append(f"  - 警告(Warning): {warning_count} 条")
        lines.append(f"  - 提示(Info): {info_count} 条")
        lines.append("")

        # 详细告警列表
        lines.append("告警详情:")
        lines.append("-" * 40)

        for i, alert in enumerate(alerts[:20], 1):  # 最多显示20条
            lines.append(f"{i}. [{alert.level.value.upper()}] {alert.indicator} - {alert.dept}")
            lines.append(f"   日期: {alert.date}, 数值: {alert.value}‰")
            lines.append(f"   描述: {alert.description}")
            lines.append(f"   建议: {alert.suggestion}")
            lines.append("")

        if len(alerts) > 20:
            lines.append(f"... 还有 {len(alerts) - 20} 条告警，请查看附件中的完整报告")

        lines.append("")
        lines.append("-" * 40)
        lines.append("本邮件由院感指标SPC告警系统自动发送")
        lines.append("请及时处理告警，保持医院感染控制措施有效")

        return "\n".join(lines)

    def _generate_email_html(self, alerts: List) -> str:
        """
        生成HTML邮件内容

        Args:
            alerts: 告警列表

        Returns:
            邮件正文HTML
        """
        # 按级别分组统计
        critical_count = sum(1 for a in alerts if a.level.value == 'critical')
        warning_count = sum(1 for a in alerts if a.level.value == 'warning')
        info_count = sum(1 for a in alerts if a.level.value == 'info')

        # 告警行HTML
        alert_rows = []
        for alert in alerts[:50]:  # 最多显示50条
            level_color = {
                'critical': '#dc3545',
                'warning': '#ffc107',
                'info': '#17a2b8'
            }.get(alert.level.value, '#6c757d')

            alert_rows.append(f"""
            <tr style="border-bottom: 1px solid #dee2e6;">
                <td style="padding: 8px;">
                    <span style="background-color: {level_color}; color: white; padding: 2px 8px; border-radius: 3px; font-size: 12px;">
                        {alert.level.value.upper()}
                    </span>
                </td>
                <td style="padding: 8px;">{alert.indicator}</td>
                <td style="padding: 8px;">{alert.dept}</td>
                <td style="padding: 8px;">{alert.date}</td>
                <td style="padding: 8px;">{alert.value}‰</td>
                <td style="padding: 8px;">{alert.description}</td>
                <td style="padding: 8px;">{alert.suggestion}</td>
            </tr>
            """)

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; }}
                .summary {{ display: flex; gap: 15px; margin: 20px 0; }}
                .summary-card {{ flex: 1; padding: 15px; border-radius: 8px; text-align: center; }}
                .critical {{ background: #dc3545; color: white; }}
                .warning {{ background: #ffc107; color: #212529; }}
                .info {{ background: #17a2b8; color: white; }}
                .alert-table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                .alert-table th {{ background: #495057; color: white; padding: 10px; text-align: left; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #dee2e6; color: #6c757d; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1 style="margin: 0;">🏥 院感指标SPC告警通知</h1>
                <p style="margin: 10px 0 0 0;">检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>

            <div class="summary">
                <div class="summary-card critical">
                    <h2 style="margin: 0;">{critical_count}</h2>
                    <p style="margin: 5px 0 0 0;">严重告警</p>
                </div>
                <div class="summary-card warning">
                    <h2 style="margin: 0;">{warning_count}</h2>
                    <p style="margin: 5px 0 0 0;">警告告警</p>
                </div>
                <div class="summary-card info">
                    <h2 style="margin: 0;">{info_count}</h2>
                    <p style="margin: 5px 0 0 0;">提示告警</p>
                </div>
            </div>

            <h3>告警详情 (共 {len(alerts)} 条)</h3>
            <table class="alert-table">
                <thead>
                    <tr>
                        <th>级别</th>
                        <th>指标</th>
                        <th>科室</th>
                        <th>日期</th>
                        <th>数值</th>
                        <th>描述</th>
                        <th>建议</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(alert_rows)}
                </tbody>
            </table>

            {'<p style="color: #6c757d;">... 还有 ' + str(len(alerts) - 50) + ' 条告警，请查看附件中的完整报告</p>' if len(alerts) > 50 else ''}

            <div class="footer">
                <p>本邮件由院感指标SPC告警系统自动发送</p>
                <p>请及时处理告警，保持医院感染控制措施有效</p>
            </div>
        </body>
        </html>
        """
        return html


def create_env_example() -> None:
    """创建 .env.example 示例文件"""
    content = """# SMTP 配置
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your_username
SMTP_PASSWORD=your_password
SMTP_FROM=noreply@hospital.com
SMTP_USE_TLS=true

# 告警收件人（多个用逗号分隔）
ALERT_RECIPIENTS=infection_control@hospital.com,supervisor@hospital.com
"""
    with open('.env.example', 'w', encoding='utf-8') as f:
        f.write(content)
    print(".env.example 已创建")


if __name__ == '__main__':
    create_env_example()