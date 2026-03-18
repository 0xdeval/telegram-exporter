import os
from datetime import datetime
from typing import List, Optional
from src.telegram_manager import TelegramManager
from src.types import Config, ChatInfo, GroupMember, GroupExport
from src.utils import (
    sanitize_filename,
    ensure_output_dir,
    save_json,
    deduplicate_members,
    log,
    load_exclude_list,
    safe_delay,
)


class GroupExporter:
    def __init__(self, telegram: TelegramManager, config: Config):
        self.telegram = telegram
        self.config = config

    async def export_group_by_id(self, group_id: int) -> None:
        """Export a single group by its ID (faster, no full scan needed)"""
        try:
            ensure_output_dir(self.config.output_dir)

            # Get group info directly by ID
            group = await self.telegram.get_group_by_id(group_id)

            log("INFO", f"Exporting group: \"{group.title}\"")

            try:
                await self.export_group(group)
            except RuntimeError as error:
                if error.args[0].startswith("FLOOD_WAIT"):
                    log("ERROR", "Hit rate limit. Stopping gracefully.")
                    return
                log("ERROR", f"Failed to export group: {error}")

            log("INFO", "Export complete!")

        except Exception as error:
            log("ERROR", f"Export failed: {error}")
            raise

    async def export_groups_by_ids(self, group_ids: List[int]) -> None:
        """Export multiple groups by their IDs"""
        try:
            ensure_output_dir(self.config.output_dir)

            if len(group_ids) == 0:
                log("WARN", "No group IDs provided")
                return

            log("INFO", f"Exporting {len(group_ids)} group(s)")

            for i, group_id in enumerate(group_ids):
                # Add delay between groups
                if i > 0:
                    await safe_delay(self.config, f"Before fetching group {i + 1}/{len(group_ids)}")

                log("INFO", f"Processing group {i + 1}/{len(group_ids)} (ID: {group_id})")

                try:
                    # Get group info directly by ID
                    group = await self.telegram.get_group_by_id(group_id)

                    log("INFO", f"Exporting group: \"{group.title}\"")
                    await self.export_group(group)

                except RuntimeError as error:
                    if error.args[0].startswith("FLOOD_WAIT"):
                        log("ERROR", "Hit rate limit. Stopping gracefully.")
                        return
                    log("WARN", f"Failed to export group {group_id}: {error}")
                    continue

            log("INFO", "Export complete!")

        except Exception as error:
            log("ERROR", f"Export failed: {error}")
            raise

    async def export_groups(self, specific_groups: Optional[List[str]] = None) -> None:
        """Export groups to JSON files"""
        try:
            ensure_output_dir(self.config.output_dir)

            # Get list of groups
            groups = await self.telegram.get_groups()

            # Filter by specific groups if provided
            if specific_groups and len(specific_groups) > 0:
                filtered_groups = []
                for group in groups:
                    if (
                        group.username in specific_groups
                        or any(sg.lower() in group.title.lower() for sg in specific_groups)
                    ):
                        filtered_groups.append(group)
                groups = filtered_groups
                log("INFO", f"Filtered to {len(groups)} matching group(s)")

            # Limit groups if configured
            if self.config.max_groups > 0:
                groups = groups[:self.config.max_groups]
                log("INFO", f"Limited to {self.config.max_groups} group(s)")

            if len(groups) == 0:
                log("WARN", "No groups found to export")
                return

            for i, group in enumerate(groups):
                log("INFO", f"Processing group {i + 1}/{len(groups)}: \"{group.title}\"")

                try:
                    await self.export_group(group)
                except RuntimeError as error:
                    if error.args[0].startswith("FLOOD_WAIT"):
                        log("ERROR", "Hit rate limit. Stopping gracefully.")
                        return
                    log("WARN", f"Failed to export \"{group.title}\": {error}")
                    continue

            log("INFO", "Export complete!")

        except Exception as error:
            log("ERROR", f"Export failed: {error}")
            raise

    async def export_group(self, group: ChatInfo) -> None:
        """Export a single group's members to JSON"""
        # Load exclude list
        exclude_list = load_exclude_list()

        # Fetch members
        members_data = await self.telegram.get_members(
            group.id, self.config.max_members_per_group
        )

        # Transform members to output format
        export_members = [
            GroupMember(
                telegram_username=m.get("username") or "",
                telegram_userhandle=f"@{m.get('username')}" if m.get("username") else "",
            )
            for m in members_data
        ]

        # Filter out excluded members
        if exclude_list:
            excluded_count = 0
            filtered_members = []
            for member in export_members:
                # Check if username (without @) is in exclude list
                if member.telegram_username not in exclude_list:
                    filtered_members.append(member)
                else:
                    excluded_count += 1
            export_members = filtered_members
            if excluded_count > 0:
                log("INFO", f"Excluded {excluded_count} member(s) from {group.title}")

        # Deduplicate
        unique_members_dicts = deduplicate_members(
            [
                {
                    "telegram_username": m.telegram_username,
                    "telegram_userhandle": m.telegram_userhandle,
                }
                for m in export_members
            ]
        )

        # Filter out empty members (both username and userhandle are empty)
        non_empty_members = [
            m for m in unique_members_dicts
            if m.get("telegram_username") or m.get("telegram_userhandle")
        ]

        if len(non_empty_members) < len(unique_members_dicts):
            empty_count = len(unique_members_dicts) - len(non_empty_members)
            log("INFO", f"Filtered out {empty_count} member(s) with no username")

        unique_members = [
            GroupMember(
                telegram_username=m.get("telegram_username") or "",
                telegram_userhandle=m.get("telegram_userhandle") or "",
            )
            for m in non_empty_members
        ]

        # Create export object
        export_data = GroupExport(
            group_name=group.title,
            members=unique_members,
            exported_at=datetime.utcnow().isoformat() + "Z",
            total_members=len(unique_members),
        )

        # Save to file
        filename = f"{sanitize_filename(group.title)}.json"
        filepath = os.path.join(self.config.output_dir, filename)

        save_json(filepath, export_data.to_dict(), self.config.dry_run)
