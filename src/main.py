import sys
import asyncio
from src.utils import load_config, log
from src.telegram_manager import TelegramManager
from src.exporter import GroupExporter


async def main():
    """Main entry point"""
    config = None
    telegram: TelegramManager = None

    try:
        # Load configuration
        config = load_config()
        log("INFO", "Configuration loaded")

        if config.dry_run:
            log("INFO", "DRY_RUN mode enabled - no files will be saved")

        # Get groups to export from command line args
        specific_groups = [arg for arg in sys.argv[1:] if not arg.startswith("--")]

        if specific_groups:
            log("INFO", f"Will attempt to export specific groups: {', '.join(specific_groups)}")

        # Connect to Telegram
        telegram = TelegramManager(config)
        await telegram.connect()

        # Export groups
        exporter = GroupExporter(telegram, config)
        await exporter.export_groups(specific_groups if specific_groups else None)

    except RuntimeError as error:
        if error.args[0].startswith("FLOOD_WAIT"):
            log("ERROR", "Rate limited by Telegram. Please wait before trying again.")
        else:
            log("ERROR", f"Fatal error: {error}")
        sys.exit(1)
    except KeyboardInterrupt:
        log("INFO", "Interrupted by user")
        sys.exit(0)
    except Exception as error:
        log("ERROR", f"Fatal error: {error}")
        sys.exit(1)
    finally:
        if telegram:
            await telegram.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
