import os
from typing import List, Optional, Tuple
from telethon import TelegramClient
from telethon.tl.types import Chat, Channel, User
from telethon.errors import FloodWaitError, ChatAdminRequiredError
from src.types import ChatInfo, Config
from src.utils import safe_delay, log


class TelegramManager:
    def __init__(self, config: Config):
        self.config = config
        self.client: Optional[TelegramClient] = None
        self.session_file = "telegram_session"

    async def connect(self) -> None:
        """Connect to Telegram and authenticate"""
        self.client = TelegramClient(self.session_file, self.config.api_id, self.config.api_hash)

        try:
            await self.client.connect()
            is_authorized = await self.client.is_user_authorized()

            if not is_authorized:
                log("INFO", "Not authorized, starting login flow...")
                await self.client.send_code_request(self.config.phone)

                code = input("Enter the code you received via Telegram: ")

                try:
                    await self.client.sign_in(self.config.phone, code)
                except Exception as e:
                    if "2FA" in str(e) or "password" in str(e).lower():
                        password = input("Enter your 2FA password: ")
                        await self.client.sign_in(password=password)
                    else:
                        raise

                me = await self.client.get_me()
                log("INFO", f"Logged in as {me.first_name}")
            else:
                me = await self.client.get_me()
                log("INFO", f"Already logged in as {me.first_name}")

        except Exception as error:
            log("ERROR", f"Connection failed: {error}")
            raise

    async def get_group_by_id(self, group_id: int) -> ChatInfo:
        """Get group info by ID"""
        if not self.client:
            raise RuntimeError("Client not connected")

        try:
            entity = await self.client.get_entity(group_id)

            if not entity:
                raise RuntimeError(f"Group with ID {group_id} not found")

            chat_info = ChatInfo(
                id=entity.id,
                title=getattr(entity, "title", "Unknown"),
                username=getattr(entity, "username", None) or "",
                is_group=True,
            )

            log("INFO", f"Retrieved group: {chat_info.title}")
            return chat_info

        except Exception as error:
            log("ERROR", f"Failed to get group {group_id}: {error}")
            raise

    async def get_groups(self) -> List[ChatInfo]:
        """Fetch list of groups from user's account"""
        if not self.client:
            raise RuntimeError("Client not connected")

        log("INFO", "Fetching chats...")
        await safe_delay(self.config, "Before getDialogs")

        try:
            groups: List[ChatInfo] = []

            # Get dialogs (conversations)
            async for dialog in self.client.iter_dialogs():
                await safe_delay(self.config, "Between chat checks")

                entity = dialog.entity
                chat_info: Optional[ChatInfo] = None

                # Check if it's a group or supergroup
                if isinstance(entity, Chat):
                    chat_info = ChatInfo(
                        id=entity.id,
                        title=entity.title or "Unknown",
                        username=getattr(entity, "username", None) or "",
                        is_group=True,
                    )
                elif isinstance(entity, Channel):
                    # Include supergroups but not broadcast channels
                    if entity.megagroup or not entity.broadcast:
                        chat_info = ChatInfo(
                            id=entity.id,
                            title=entity.title or "Unknown",
                            username=getattr(entity, "username", None) or "",
                            is_group=True,
                        )

                if chat_info:
                    groups.append(chat_info)

            log("INFO", f"Found {len(groups)} groups/chats")
            return groups

        except FloodWaitError as e:
            log("ERROR", f"Rate limited! Need to wait {e.seconds} seconds. Stopping gracefully.")
            raise RuntimeError(f"FLOOD_WAIT_{e.seconds}")

    async def get_members(
        self, group_id: int, limit: int = 0
    ) -> List[dict]:
        """Fetch members from a group"""
        if not self.client:
            raise RuntimeError("Client not connected")

        members: List[dict] = []
        max_limit = limit if limit > 0 else float('inf')
        count = 0

        try:
            # Use iter_participants for pagination
            async for participant in self.client.iter_participants(group_id):
                if len(members) >= max_limit:
                    break

                await safe_delay(self.config, f"Fetching member {count + 1}")

                username = getattr(participant, "username", None) or ""
                members.append({
                    "username": username,
                    "first_name": getattr(participant, "first_name", ""),
                })
                count += 1

            log("INFO", f"Fetched {len(members)} members from group {group_id}")
            return members

        except FloodWaitError as e:
            log("ERROR", f"Rate limited while fetching members! Need to wait {e.seconds} seconds.")
            raise RuntimeError(f"FLOOD_WAIT_{e.seconds}")
        except ChatAdminRequiredError:
            log("WARN", f"No admin access to group {group_id}, skipping")
            return []
        except Exception as error:
            if "FLOOD_WAIT" in str(error):
                raise
            log("WARN", f"Error fetching members: {error}")
            return []

    async def disconnect(self) -> None:
        """Disconnect from Telegram"""
        if self.client:
            await self.client.disconnect()
            log("INFO", "Disconnected from Telegram")
