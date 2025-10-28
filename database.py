import asyncpg
import os
from typing import Optional, List, Tuple

class Database:
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        self.pool = await asyncpg.create_pool(
            os.getenv('DATABASE_URL'),
            min_size=1,
            max_size=10
        )
    
    async def close(self):
        if self.pool:
            await self.pool.close()
    
    async def get_config(self, guild_id: int) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                'SELECT * FROM config WHERE guild_id = $1',
                guild_id
            )
            return dict(row) if row else None
    
    async def set_hashtag(self, guild_id: int, hashtag: str) -> bool:
        async with self.pool.acquire() as conn:
            config = await self.get_config(guild_id)
            if config and config.get('has_registrations'):
                return False
            
            await conn.execute('''
                INSERT INTO config (guild_id, hashtag)
                VALUES ($1, $2)
                ON CONFLICT (guild_id)
                DO UPDATE SET hashtag = $2
            ''', guild_id, hashtag)
            return True
    
    async def set_tag_config(self, guild_id: int, enabled: bool, tag_value: str = None, tag_quantity: int = 1):
        async with self.pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO config (guild_id, tag_enabled, tag_value, tag_quantity)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (guild_id)
                DO UPDATE SET tag_enabled = $2, tag_value = $3, tag_quantity = $4
            ''', guild_id, enabled, tag_value, tag_quantity)
    
    async def register_user(self, guild_id: int, channel_id: int, user_id: int, 
                           full_name: str, hashtag: str, message_id: int = None) -> Tuple[bool, str]:
        async with self.pool.acquire() as conn:
            is_blacklisted = await conn.fetchval(
                'SELECT COUNT(*) FROM blacklist WHERE guild_id = $1 AND user_id = $2',
                guild_id, user_id
            )
            if is_blacklisted:
                return False, "Você está na blacklist e não pode se inscrever."
            
            try:
                await conn.execute('''
                    INSERT INTO registrations (guild_id, channel_id, user_id, full_name, hashtag, message_id)
                    VALUES ($1, $2, $3, $4, $5, $6)
                ''', guild_id, channel_id, user_id, full_name, hashtag, message_id)
                
                await conn.execute('''
                    INSERT INTO config (guild_id, has_registrations)
                    VALUES ($1, TRUE)
                    ON CONFLICT (guild_id)
                    DO UPDATE SET has_registrations = TRUE
                ''', guild_id)
                
                return True, "Inscrição realizada com sucesso!"
            except asyncpg.UniqueViolationError as e:
                if 'user_id' in str(e):
                    return False, "Você já está inscrito!"
                elif 'full_name' in str(e):
                    return False, "Este nome já foi usado por outra pessoa!"
                return False, "Erro ao se inscrever."
    
    async def get_registration(self, guild_id: int, user_id: int) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                'SELECT * FROM registrations WHERE guild_id = $1 AND user_id = $2',
                guild_id, user_id
            )
            return dict(row) if row else None
    
    async def get_all_registrations(self, guild_id: int) -> List[dict]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                'SELECT * FROM registrations WHERE guild_id = $1 ORDER BY created_at',
                guild_id
            )
            return [dict(row) for row in rows]
    
    async def remove_registration(self, guild_id: int, user_id: int) -> bool:
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                'DELETE FROM registrations WHERE guild_id = $1 AND user_id = $2',
                guild_id, user_id
            )
            return result != 'DELETE 0'
    
    async def clear_registrations(self, guild_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                'DELETE FROM registrations WHERE guild_id = $1',
                guild_id
            )
            await conn.execute('''
                UPDATE config SET has_registrations = FALSE
                WHERE guild_id = $1
            ''', guild_id)
    
    async def clear_all(self, guild_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute('DELETE FROM registrations WHERE guild_id = $1', guild_id)
            await conn.execute('DELETE FROM role_tickets WHERE guild_id = $1', guild_id)
            await conn.execute('DELETE FROM config WHERE guild_id = $1', guild_id)
    
    async def add_role_ticket(self, guild_id: int, role_id: int, quantity: int = 1) -> Tuple[bool, str]:
        async with self.pool.acquire() as conn:
            try:
                await conn.execute('''
                    INSERT INTO role_tickets (guild_id, role_id, quantity)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (guild_id, role_id)
                    DO UPDATE SET quantity = $3
                ''', guild_id, role_id, quantity)
                return True, "Ficha adicionada ao cargo com sucesso!"
            except Exception as e:
                return False, f"Erro ao adicionar ficha: {str(e)}"
    
    async def remove_role_ticket(self, guild_id: int, role_id: int) -> bool:
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                'DELETE FROM role_tickets WHERE guild_id = $1 AND role_id = $2',
                guild_id, role_id
            )
            return result != 'DELETE 0'
    
    async def get_role_tickets(self, guild_id: int) -> dict:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                'SELECT role_id, quantity FROM role_tickets WHERE guild_id = $1',
                guild_id
            )
            return {row['role_id']: row['quantity'] for row in rows}
    
    async def get_all_blacklist(self, guild_id: int) -> List[dict]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                'SELECT user_id, reason, created_at FROM blacklist WHERE guild_id = $1 ORDER BY created_at',
                guild_id
            )
            return [dict(row) for row in rows]
    
    async def remove_from_blacklist(self, guild_id: int, user_id: int) -> bool:
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                'DELETE FROM blacklist WHERE guild_id = $1 AND user_id = $2',
                guild_id, user_id
            )
            return result != 'DELETE 0'
    
    async def set_auto_clean(self, guild_id: int, enabled: bool):
        async with self.pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO config (guild_id, auto_clean)
                VALUES ($1, $2)
                ON CONFLICT (guild_id)
                DO UPDATE SET auto_clean = $2
            ''', guild_id, enabled)
    
    async def get_auto_clean(self, guild_id: int) -> bool:
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(
                'SELECT auto_clean FROM config WHERE guild_id = $1',
                guild_id
            )
            return result or False
    
    async def add_to_blacklist(self, guild_id: int, user_id: int, reason: str = None) -> bool:
        async with self.pool.acquire() as conn:
            try:
                await conn.execute('''
                    INSERT INTO blacklist (guild_id, user_id, reason)
                    VALUES ($1, $2, $3)
                ''', guild_id, user_id, reason)
                return True
            except asyncpg.UniqueViolationError:
                return False
    
    async def update_message_id(self, guild_id: int, user_id: int, message_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute('''
                UPDATE registrations 
                SET message_id = $3
                WHERE guild_id = $1 AND user_id = $2
            ''', guild_id, user_id, message_id)
    
    async def get_statistics(self, guild_id: int) -> dict:
        async with self.pool.acquire() as conn:
            total_registrations = await conn.fetchval(
                'SELECT COUNT(*) FROM registrations WHERE guild_id = $1',
                guild_id
            )
            
            registrations = await self.get_all_registrations(guild_id)
            
            return {
                'total_registrations': total_registrations,
                'registrations': registrations
            }
