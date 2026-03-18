#!/usr/bin/env python3
"""Entry point for Telegram Exporter"""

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

        # Check for --list-groups flag
        if "--list-groups" in sys.argv:
            telegram = TelegramManager(config)
            await telegram.connect()
            groups = await telegram.get_groups()
            print("\n" + "="*60)
            print("Available Groups and Their IDs:")
            print("="*60)
            for i, group in enumerate(groups, 1):
                print(f"{i}. {group.title}")
                print(f"   ID: {group.id}")
                if group.username:
                    print(f"   Username: @{group.username}")
                print()
            print("="*60)
            print(f"Total: {len(groups)} groups")
            print("="*60 + "\n")
            await telegram.disconnect()
            return

        # Check for --group-id flag (supports single or comma-separated)
        group_ids = []
        if "--group-id" in sys.argv:
            idx = sys.argv.index("--group-id")
            if idx + 1 < len(sys.argv):
                try:
                    group_id_value = sys.argv[idx + 1]

                    # Check if comma-separated (e.g., "123,456,789")
                    if "," in group_id_value:
                        group_ids = [int(gid.strip()) for gid in group_id_value.split(",")]
                    else:
                        # Single group ID
                        group_ids = [int(group_id_value)]
                except ValueError:
                    log("ERROR", f"Invalid group ID(s): {sys.argv[idx + 1]}")
                    log("ERROR", "Format: --group-id 123 or --group-id 123,456,789")
                    sys.exit(1)

        if group_ids:
            log("INFO", f"Will export {len(group_ids)} group(s) by ID: {group_ids}")

        # Get groups to export from command line args
        specific_groups = [arg for arg in sys.argv[1:] if not arg.startswith("--") and not arg.lstrip('-').isdigit()]

        if specific_groups:
            log("INFO", f"Will attempt to export specific groups: {', '.join(specific_groups)}")

        # Connect to Telegram
        telegram = TelegramManager(config)
        await telegram.connect()

        # Export groups
        exporter = GroupExporter(telegram, config)

        # If group_ids are provided, export those specific groups directly
        if group_ids:
            await exporter.export_groups_by_ids(group_ids)
        else:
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
