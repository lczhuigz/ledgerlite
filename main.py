"""轻账本 LedgerLite 启动入口。

用法::

    uv run main.py              # 启动桌面界面
    uv run main.py --selftest   # 自检（打包后验证 exe 用）
    uv run main.py --version
"""

from __future__ import annotations

import argparse
import sys

from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from src import __version__, config
from src.service.context import ServiceContainer
from src.ui import theme
from src.ui.login_window import LoginWindow
from src.ui.main_window import MainWindow
from src.utils.logger import get_logger, setup_logging


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="LedgerLite", description="轻账本 - 本地个人记账")
    parser.add_argument("--version", action="store_true", help="显示版本号后退出")
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="自检：初始化数据库、检查依赖与资源，结果写入 logs/selftest.log",
    )
    args, _unknown = parser.parse_known_args(argv)
    return args


def install_excepthook(logger) -> None:
    """捕获未处理异常：写日志 + 友好提示，避免界面直接闪退。"""

    def hook(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logger.critical(
            "未捕获异常：%s", exc_value, exc_info=(exc_type, exc_value, exc_tb)
        )
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None,
                "程序遇到问题",
                f"发生未预期的错误：\n{exc_value}\n\n"
                f"详细信息已写入日志：\n{config.LOG_PATH}",
            )

    sys.excepthook = hook


def create_context() -> ServiceContainer | None:
    """初始化数据库与服务容器，失败时给出可读提示。"""
    logger = get_logger("LedgerLite.main")
    try:
        return ServiceContainer.create()
    except Exception as exc:
        logger.exception("初始化数据库失败")
        QMessageBox.critical(
            None,
            "启动失败",
            f"无法初始化数据库：\n{exc}\n\n请检查目录权限：{config.DATA_DIR}",
        )
        return None


def run_selftest() -> int:
    """不打开界面，验证依赖、数据库与内置资源是否可用。

    打包成 exe 后没有控制台，结果同时写入 logs/selftest.log。
    """
    logger = setup_logging()
    lines: list[str] = [f"轻账本 v{__version__} 自检", f"数据目录：{config.BASE_DIR}"]
    ok = True
    try:
        from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR

        lines.append(f"PyQt6 {PYQT_VERSION_STR} / Qt {QT_VERSION_STR}")

        import matplotlib

        lines.append(f"matplotlib {matplotlib.__version__}")

        # 创建 QApplication 但不显示任何窗口，用于验证 Qt 平台插件是否被正确打包
        qapp = QApplication.instance() or QApplication([])
        lines.append(f"Qt 平台插件：{qapp.platformName()}")

        from src.db.connection import SCHEMA_FILE

        lines.append(f"内置 schema：{SCHEMA_FILE.name}，存在={SCHEMA_FILE.exists()}")
        if not SCHEMA_FILE.exists():
            raise FileNotFoundError(f"找不到 {SCHEMA_FILE}")

        ctx = ServiceContainer.create()
        try:
            lines.append(f"数据库：{ctx.db.path}")
            lines.append(f"预置分类：{len(ctx.categories.list_all())} 条")
            lines.append(f"账号数：{ctx.users.count()}")
        finally:
            ctx.close()
        lines.append("结果：通过")
    except Exception as exc:  # 自检需要吞掉异常并给出结论
        ok = False
        lines.append(f"结果：失败 - {exc}")
        logger.exception("自检失败")

    text = "\n".join(lines)
    logger.info("自检%s\n%s", "通过" if ok else "失败", text)
    if sys.stdout is not None:  # 打包成窗口程序后 stdout 为 None
        print(text)
    try:
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)
        (config.LOG_DIR / "selftest.log").write_text(text + "\n", encoding="utf-8")
    except OSError:  # 只读目录时不影响退出码
        pass
    return 0 if ok else 1


def main() -> int:
    args = parse_args(sys.argv[1:])
    config.ensure_dirs()
    logger = setup_logging()

    if args.version:
        text = f"{config.APP_NAME} v{__version__}"
        if sys.stdout is not None:
            print(text)
        logger.info(text)
        return 0

    if args.selftest:
        return run_selftest()

    logger.info("=" * 60)
    logger.info("启动 %s v%s", config.APP_NAME, __version__)

    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_EN_NAME)
    app.setApplicationDisplayName(config.APP_NAME)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.stylesheet())

    icon_file = config.resource_path("assets", "app.ico")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))

    install_excepthook(logger)

    ctx = create_context()
    if ctx is None:
        return 1
    app.aboutToQuit.connect(ctx.close)

    windows: dict[str, object] = {}

    def show_login() -> None:
        login = LoginWindow(ctx)
        login.logged_in.connect(show_main)
        login.show()
        windows["login"] = login
        logger.info("显示登录界面")

    def show_main(user) -> None:
        window = MainWindow(ctx, user)
        window.logout_requested.connect(show_login)
        window.show()
        windows["main"] = window
        logger.info("进入主界面：%s", getattr(user, "username", "unknown"))

    show_login()
    exit_code = app.exec()
    logger.info("程序退出，exit_code=%s", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
