import discord
from discord import app_commands
from discord.ext import commands
import os
from dotenv import load_dotenv
from database import Database
from validators import validate_full_name, is_valid_hashtag
from typing import Optional
from aiohttp import web

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix='!', intents=intents)
db = Database()

@bot.event
async def on_ready():
    await db.connect()
    print(f'{bot.user} está online e pronto!')
    try:
        synced = await bot.tree.sync()
        print(f'Sincronizados {len(synced)} comandos')
    except Exception as e:
        print(f'Erro ao sincronizar comandos: {e}')

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    auto_clean = await db.get_auto_clean(message.guild.id)
    if auto_clean and not message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except:
            pass
    
    await bot.process_commands(message)

def is_admin():
    async def predicate(interaction: discord.Interaction) -> bool:
        return interaction.user.guild_permissions.administrator
    return app_commands.check(predicate)

def has_server_tag(member: discord.Member, tag_value: str) -> bool:
    if not tag_value:
        return False
    return tag_value.lower() in member.display_name.lower()

async def calculate_tickets(member: discord.Member, guild_id: int, config: dict) -> tuple[int, list[str]]:
    tickets = 1
    sources = []
    
    role_tickets = await db.get_role_tickets(guild_id)
    
    for role in member.roles:
        if role.id in role_tickets:
            quantity = role_tickets[role.id]
            tickets += quantity
            sources.append(role.name)
    
    if config and config.get('tag_enabled'):
        tag_value = config.get('tag_value', '')
        tag_quantity = config.get('tag_quantity', 1)
        if has_server_tag(member, tag_value):
            tickets += tag_quantity
            sources.append('TAG')
    
    return tickets, sources

@bot.tree.command(name="inscrever", description="Inscreva-se no sorteio")
@app_commands.describe(
    nome="Seu primeiro nome (sem números)",
    sobrenome="Seu sobrenome (sem números)",
    hashtag="Hashtag oficial do sorteio"
)
async def inscrever(interaction: discord.Interaction, nome: str, sobrenome: str, hashtag: str):
    config = await db.get_config(interaction.guild_id)
    
    if not config or not config.get('hashtag'):
        await interaction.response.send_message(
            "❌ Nenhuma hashtag foi definida ainda. Aguarde um administrador configurar o sorteio.",
            ephemeral=True
        )
        return
    
    if not is_valid_hashtag(hashtag, config['hashtag']):
        await interaction.response.send_message(
            f"❌ Hashtag inválida! Use a hashtag oficial: **{config['hashtag']}**",
            ephemeral=True
        )
        return
    
    is_valid, result = validate_full_name(nome, sobrenome)
    if not is_valid:
        await interaction.response.send_message(f"❌ {result}", ephemeral=True)
        return
    
    full_name = result
    
    success, msg = await db.register_user(
        interaction.guild_id,
        interaction.channel_id,
        interaction.user.id,
        full_name,
        hashtag,
        None
    )
    
    if success:
        await interaction.response.send_message(f"**{full_name}**\n{hashtag}")
        
        message = await interaction.original_response()
        await message.add_reaction("✅")
        
        await db.update_message_id(interaction.guild_id, interaction.user.id, message.id)
    else:
        await interaction.response.send_message(f"❌ {msg}", ephemeral=True)

@bot.tree.command(name="hashtag", description="[ADMIN] Define a hashtag oficial do sorteio")
@app_commands.describe(hashtag="Hashtag que os participantes devem usar")
@is_admin()
async def set_hashtag(interaction: discord.Interaction, hashtag: str):
    success = await db.set_hashtag(interaction.guild_id, hashtag)
    
    if success:
        await interaction.response.send_message(
            f"✅ Hashtag definida como: **{hashtag}**",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "❌ Não é possível alterar a hashtag após o início das inscrições!",
            ephemeral=True
        )

@bot.tree.command(name="verificar", description="Verifique seu status de inscrição")
async def verificar(interaction: discord.Interaction):
    registration = await db.get_registration(interaction.guild_id, interaction.user.id)
    
    if not registration:
        await interaction.response.send_message(
            "❌ Você não está inscrito no sorteio.",
            ephemeral=True
        )
        return
    
    config = await db.get_config(interaction.guild_id)
    member = interaction.guild.get_member(interaction.user.id)
    tickets, sources = await calculate_tickets(member, interaction.guild_id, config)
    
    response = f"✅ Você está inscrito como: **{registration['full_name']}**\n"
    response += f"Fichas: **{tickets}**\n"
    
    if sources:
        response += f"Fichas extras de: {', '.join(sources)}"
    
    await interaction.response.send_message(response, ephemeral=True)

@bot.tree.command(name="tag", description="[ADMIN] Configura TAG do servidor para fichas extras")
@app_commands.describe(
    ativar="Ativar ou desativar a verificação de tag",
    valor="Texto da tag a ser verificado (ex: VTH, ⚡)",
    quantidade="Quantidade de fichas extras que a TAG dá"
)
@is_admin()
async def set_tag(interaction: discord.Interaction, ativar: bool, valor: Optional[str] = None, quantidade: int = 1):
    if ativar and not valor:
        await interaction.response.send_message(
            "❌ Você precisa especificar o valor da tag ao ativar!",
            ephemeral=True
        )
        return
    
    await db.set_tag_config(interaction.guild_id, ativar, valor if ativar else None, quantidade)
    
    if ativar:
        await interaction.response.send_message(
            f"✅ Verificação de tag ativada!\nTag: **{valor}**\nFichas extras: **+{quantidade}**",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "✅ Verificação de tag desativada!",
            ephemeral=True
        )

@bot.tree.command(name="fichas", description="[ADMIN] Adiciona fichas extras para um cargo")
@app_commands.describe(
    cargo="Cargo que receberá fichas extras",
    quantidade="Quantidade de fichas extras"
)
@is_admin()
async def add_fichas(interaction: discord.Interaction, cargo: discord.Role, quantidade: int = 1):
    success, msg = await db.add_role_ticket(interaction.guild_id, cargo.id, quantidade)
    
    if success:
        await interaction.response.send_message(
            f"✅ Cargo **{cargo.name}** agora dá **+{quantidade}** fichas extras!",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(f"❌ {msg}", ephemeral=True)

@bot.tree.command(name="remover_fichas", description="[ADMIN] Remove fichas extras de um cargo")
@app_commands.describe(cargo="Cargo que perderá as fichas extras")
@is_admin()
async def remove_fichas(interaction: discord.Interaction, cargo: discord.Role):
    success = await db.remove_role_ticket(interaction.guild_id, cargo.id)
    
    if success:
        await interaction.response.send_message(
            f"✅ Fichas extras removidas do cargo **{cargo.name}**!",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "❌ Este cargo não tinha fichas extras configuradas!",
            ephemeral=True
        )

@bot.tree.command(name="lista", description="[ADMIN] Lista todos os participantes")
@app_commands.describe(formato="Formato da lista")
@app_commands.choices(formato=[
    app_commands.Choice(name="Lista simples", value="simples"),
    app_commands.Choice(name="Com fichas extras", value="fichas")
])
@is_admin()
async def lista(interaction: discord.Interaction, formato: app_commands.Choice[str] = None):
    registrations = await db.get_all_registrations(interaction.guild_id)
    
    if not registrations:
        await interaction.response.send_message(
            "📋 Nenhum participante inscrito ainda.",
            ephemeral=True
        )
        return
    
    config = await db.get_config(interaction.guild_id)
    com_fichas = formato and formato.value == "fichas"
    
    if com_fichas:
        lines = []
        for reg in registrations:
            member = interaction.guild.get_member(reg['user_id'])
            if not member:
                lines.append(reg['full_name'])
                continue
            
            tickets, sources = await calculate_tickets(member, interaction.guild_id, config)
            lines.append(reg['full_name'])
            for source in sources:
                lines.append(f"{reg['full_name']} - {source}")
    else:
        names = sorted([reg['full_name'] for reg in registrations])
        lines = names
    
    response = "\n".join(lines)
    
    if len(response) > 2000:
        chunks = [response[i:i+2000] for i in range(0, len(response), 2000)]
        await interaction.response.send_message(chunks[0], ephemeral=True)
        for chunk in chunks[1:]:
            await interaction.followup.send(chunk, ephemeral=True)
    else:
        await interaction.response.send_message(response, ephemeral=True)

@bot.tree.command(name="exportar", description="[ADMIN] Exporta lista de participantes")
@app_commands.describe(formato="Formato da lista")
@app_commands.choices(formato=[
    app_commands.Choice(name="Lista simples", value="simples"),
    app_commands.Choice(name="Com fichas extras", value="fichas")
])
@is_admin()
async def exportar(interaction: discord.Interaction, formato: app_commands.Choice[str] = None):
    registrations = await db.get_all_registrations(interaction.guild_id)
    
    if not registrations:
        await interaction.response.send_message(
            "📋 Nenhum participante para exportar.",
            ephemeral=True
        )
        return
    
    await interaction.response.defer(ephemeral=True)
    
    config = await db.get_config(interaction.guild_id)
    com_fichas = formato and formato.value == "fichas"
    
    if com_fichas:
        lines = []
        for reg in registrations:
            member = interaction.guild.get_member(reg['user_id'])
            if not member:
                lines.append(reg['full_name'])
                continue
            
            tickets, sources = await calculate_tickets(member, interaction.guild_id, config)
            lines.append(reg['full_name'])
            for source in sources:
                lines.append(f"{reg['full_name']} - {source}")
    else:
        names = sorted([reg['full_name'] for reg in registrations])
        lines = names
    
    content = "\n".join(lines)
    
    import io
    file = discord.File(
        fp=io.BytesIO(content.encode('utf-8')),
        filename=f"participantes_{interaction.guild_id}.txt"
    )
    
    await interaction.followup.send(
        "📁 Lista de participantes:",
        file=file,
        ephemeral=True
    )

class ClearView(discord.ui.View):
    def __init__(self, guild_id: int, channel_id: int):
        super().__init__(timeout=60)
        self.guild_id = guild_id
        self.channel_id = channel_id
    
    @discord.ui.button(label="Limpar inscrições", style=discord.ButtonStyle.danger)
    async def clear_registrations(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        
        await db.clear_registrations(self.guild_id)
        
        channel = interaction.guild.get_channel(self.channel_id)
        if channel:
            async for message in channel.history(limit=200):
                if message.author == bot.user:
                    try:
                        await message.delete()
                    except:
                        pass
        
        try:
            await interaction.message.delete()
        except:
            pass
        
        self.stop()
    
    @discord.ui.button(label="Apagar tudo", style=discord.ButtonStyle.danger)
    async def clear_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        
        await db.clear_all(self.guild_id)
        
        channel = interaction.guild.get_channel(self.channel_id)
        if channel:
            async for message in channel.history(limit=200):
                if message.author == bot.user:
                    try:
                        await message.delete()
                    except:
                        pass
        
        try:
            await interaction.message.delete()
        except:
            pass
        
        self.stop()
    
    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        
        try:
            await interaction.message.delete()
        except:
            pass
        
        self.stop()

@bot.tree.command(name="limpar", description="[ADMIN] Limpa inscrições e mensagens")
@is_admin()
async def limpar(interaction: discord.Interaction):
    view = ClearView(interaction.guild_id, interaction.channel_id)
    await interaction.response.send_message(
        "⚠️ Escolha uma opção:",
        view=view,
        ephemeral=True
    )

@bot.tree.command(name="limpar_chat", description="[ADMIN] Ativa/desativa limpeza automática de mensagens")
@app_commands.describe(ativar="Ativar ou desativar a limpeza automática")
@is_admin()
async def limpar_chat(interaction: discord.Interaction, ativar: bool):
    await db.set_auto_clean(interaction.guild_id, ativar)
    
    if ativar:
        await interaction.response.send_message(
            "✅ Limpeza automática **ATIVADA**!\nMensagens de não-admins serão deletadas automaticamente.",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "✅ Limpeza automática **DESATIVADA**!",
            ephemeral=True
        )

@bot.tree.command(name="atualizar", description="[ADMIN] Atualiza fichas dos participantes")
@is_admin()
async def atualizar(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    
    registrations = await db.get_all_registrations(interaction.guild_id)
    config = await db.get_config(interaction.guild_id)
    
    changes = []
    for reg in registrations:
        member = interaction.guild.get_member(reg['user_id'])
        if member:
            tickets, sources = await calculate_tickets(member, interaction.guild_id, config)
            if sources:
                changes.append(f"**{reg['full_name']}**: {tickets} fichas ({', '.join(sources)})")
    
    if changes:
        response = "📊 **Atualização de Fichas:**\n\n" + "\n".join(changes[:20])
        if len(changes) > 20:
            response += f"\n\n... e mais {len(changes) - 20} participantes"
        
        await interaction.followup.send(response, ephemeral=True)
    else:
        await interaction.followup.send(
            "✅ Lista atualizada! Nenhuma alteração encontrada.",
            ephemeral=True
        )

class BlacklistView(discord.ui.View):
    def __init__(self, guild_id: int, blacklist_data: list):
        super().__init__(timeout=120)
        self.guild_id = guild_id
        self.blacklist_data = blacklist_data
        
        if blacklist_data:
            for data in blacklist_data[:5]:
                button = discord.ui.Button(
                    label=f"Desbanir {data['user_id']}",
                    style=discord.ButtonStyle.success,
                    custom_id=f"unban_{data['user_id']}"
                )
                button.callback = self.create_unban_callback(data['user_id'])
                self.add_item(button)
    
    def create_unban_callback(self, user_id: int):
        async def callback(interaction: discord.Interaction):
            success = await db.remove_from_blacklist(self.guild_id, user_id)
            if success:
                await interaction.response.send_message(
                    f"✅ Usuário <@{user_id}> removido da blacklist!",
                    ephemeral=True
                )
            else:
                await interaction.response.send_message(
                    "❌ Erro ao remover da blacklist!",
                    ephemeral=True
                )
        return callback
    
    @discord.ui.button(label="Banir novo usuário", style=discord.ButtonStyle.danger, row=4)
    async def ban_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(BanModal(self.guild_id))
    
    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary, row=4)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("❌ Operação cancelada.", ephemeral=True)
        self.stop()

class BanModal(discord.ui.Modal, title="Banir Usuário"):
    def __init__(self, guild_id: int):
        super().__init__()
        self.guild_id = guild_id
    
    user_id = discord.ui.TextInput(
        label="ID do Usuário",
        placeholder="Cole o ID do usuário aqui",
        required=True
    )
    
    reason = discord.ui.TextInput(
        label="Motivo",
        placeholder="Motivo do banimento",
        style=discord.TextStyle.paragraph,
        required=True
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        try:
            uid = int(self.user_id.value)
            user = await bot.fetch_user(uid)
            
            success = await db.add_to_blacklist(self.guild_id, uid, self.reason.value)
            
            if success:
                await db.remove_registration(self.guild_id, uid)
                
                registration = await db.get_registration(self.guild_id, uid)
                if registration and registration.get('message_id'):
                    try:
                        channel = interaction.guild.get_channel(registration['channel_id'])
                        message = await channel.fetch_message(registration['message_id'])
                        await message.delete()
                    except:
                        pass
                
                try:
                    await user.send(
                        f"❌ Você foi removido da inscrição do sorteio em **{interaction.guild.name}**.\n"
                        f"**Motivo:** {self.reason.value}"
                    )
                except:
                    pass
                
                await interaction.response.send_message(
                    f"✅ {user.mention} foi banido da blacklist!\n**Motivo:** {self.reason.value}",
                    ephemeral=True
                )
            else:
                await interaction.response.send_message(
                    "❌ Este usuário já está na blacklist!",
                    ephemeral=True
                )
        except ValueError:
            await interaction.response.send_message(
                "❌ ID inválido! Use apenas números.",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ Erro: {str(e)}",
                ephemeral=True
            )

@bot.tree.command(name="blacklist", description="[ADMIN] Gerencia a blacklist de usuários")
@is_admin()
async def blacklist(interaction: discord.Interaction):
    blacklist_data = await db.get_all_blacklist(interaction.guild_id)
    
    if blacklist_data:
        response = "🚫 **Usuários na Blacklist:**\n\n"
        for data in blacklist_data:
            user_mention = f"<@{data['user_id']}>"
            reason = data['reason'] or "Sem motivo"
            response += f"{user_mention} - **Motivo:** {reason}\n"
    else:
        response = "✅ Nenhum usuário na blacklist."
    
    view = BlacklistView(interaction.guild_id, blacklist_data)
    await interaction.response.send_message(response, view=view, ephemeral=True)

@bot.tree.command(name="remover_usuario", description="[ADMIN] Remove um participante da inscrição")
@app_commands.describe(
    usuario="Usuário a ser removido",
    motivo="Motivo da remoção"
)
@is_admin()
async def remover_usuario(interaction: discord.Interaction, usuario: discord.User, motivo: Optional[str] = "Sem motivo especificado"):
    registration = await db.get_registration(interaction.guild_id, usuario.id)
    
    if not registration:
        await interaction.response.send_message(
            "❌ Este usuário não está inscrito!",
            ephemeral=True
        )
        return
    
    success = await db.remove_registration(interaction.guild_id, usuario.id)
    
    if success:
        if registration.get('message_id'):
            try:
                channel = interaction.guild.get_channel(registration['channel_id'])
                message = await channel.fetch_message(registration['message_id'])
                await message.delete()
            except:
                pass
        
        try:
            await usuario.send(
                f"❌ Você foi removido da inscrição do sorteio em **{interaction.guild.name}**.\n"
                f"**Motivo:** {motivo}"
            )
        except:
            pass
        
        await interaction.response.send_message(
            f"✅ {usuario.mention} foi removido da lista!\n**Motivo:** {motivo}",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "❌ Erro ao remover participante!",
            ephemeral=True
        )

@bot.tree.command(name="estatisticas", description="[ADMIN] Exibe estatísticas do sorteio")
@is_admin()
async def estatisticas(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    
    stats = await db.get_statistics(interaction.guild_id)
    config = await db.get_config(interaction.guild_id)
    
    total = stats['total_registrations']
    
    total_tickets = 0
    by_role = {}
    with_tag = 0
    
    for reg in stats['registrations']:
        member = interaction.guild.get_member(reg['user_id'])
        if member:
            tickets, sources = await calculate_tickets(member, interaction.guild_id, config)
            total_tickets += tickets
            
            for source in sources:
                if 'TAG' in source:
                    with_tag += 1
                else:
                    role_name = source.split(' (+')[0]
                    by_role[role_name] = by_role.get(role_name, 0) + 1
    
    response = f"📊 **Estatísticas do Sorteio**\n\n"
    response += f"Total de inscritos: **{total}**\n"
    response += f"Total de fichas: **{total_tickets}**\n\n"
    
    if by_role:
        response += "**Fichas por cargo:**\n"
        for role, count in by_role.items():
            response += f"  • {role}: {count} participantes\n"
    
    if with_tag > 0:
        response += f"\n**Com TAG do servidor:** {with_tag} participantes\n"
    
    await interaction.followup.send(response, ephemeral=True)

@bot.tree.command(name="anunciar", description="[ADMIN] Envia um anúncio no canal")
@app_commands.describe(
    mensagem="Texto do anúncio",
    embed="Enviar como embed estilizado",
    titulo="Título do embed (se embed=True)",
    cor="Cor do embed em hex (ex: #FF0000)",
    anexo="Imagem/vídeo/GIF para anexar"
)
@is_admin()
async def anunciar(interaction: discord.Interaction, mensagem: str, embed: bool = False, 
                   titulo: Optional[str] = None, cor: Optional[str] = None,
                   anexo: Optional[discord.Attachment] = None):
    
    files = []
    if anexo:
        files.append(await anexo.to_file())
    
    if embed:
        embed_color = discord.Color.blue()
        if cor:
            try:
                embed_color = discord.Color(int(cor.replace('#', ''), 16))
            except:
                pass
        
        embed_msg = discord.Embed(
            title=titulo or "Anúncio",
            description=mensagem,
            color=embed_color
        )
        
        if anexo and anexo.content_type and anexo.content_type.startswith('image'):
            embed_msg.set_image(url=anexo.url)
            await interaction.channel.send(embed=embed_msg)
        else:
            await interaction.channel.send(embed=embed_msg, files=files)
    else:
        await interaction.channel.send(mensagem, files=files)
    
    await interaction.response.send_message(
        "✅ Anúncio enviado!",
        ephemeral=True
    )

@bot.tree.command(name="ajuda", description="Lista de comandos disponíveis")
async def ajuda(interaction: discord.Interaction):
    is_admin = interaction.user.guild_permissions.administrator
    
    if is_admin:
        response = """**Comandos Disponíveis:**

**Comandos Públicos:**
`/inscrever` - Inscreva-se no sorteio
`/verificar` - Verifique seu status e fichas
`/ajuda` - Mostra esta mensagem

**Comandos Administrativos:**
`/hashtag` - Define a hashtag oficial
`/fichas` - Adiciona fichas extras a um cargo
`/remover_fichas` - Remove fichas extras de um cargo
`/tag` - Configura TAG do servidor para fichas
`/lista` - Lista todos os participantes
`/exportar` - Exporta lista de participantes
`/atualizar` - Atualiza fichas dos participantes
`/remover_usuario` - Remove um participante
`/blacklist` - Gerencia blacklist
`/limpar` - Limpa inscrições ou tudo
`/limpar_chat` - Ativa/desativa auto-limpeza
`/estatisticas` - Mostra estatísticas
`/anunciar` - Envia um anúncio"""
    else:
        response = """**Comandos Disponíveis:**

`/inscrever` - Inscreva-se no sorteio
`/verificar` - Verifique seu status e fichas
`/ajuda` - Mostra esta mensagem"""
    
    await interaction.response.send_message(response, ephemeral=True)

# Criar aplicação web
app = web.Application()

async def handle_root(request):
    return web.Response(text="Bot está online!", status=200)

app.router.add_get("/", handle_root)

async def start_bot():
    async with bot:
        await bot.start(os.getenv('DISCORD_BOT_TOKEN'))

if __name__ == "__main__":
    web_app = web.Application()
    web_app.router.add_get("/", lambda r: web.Response(text="Bot está online!"))
    
    async def start():
        runner = web.AppRunner(web_app)
        await runner.setup()
        site = web.TCPSite(runner, '0.0.0.0', int(os.getenv('PORT', 8080)))
        await site.start()
        await bot.start(os.getenv('DISCORD_BOT_TOKEN'))

    asyncio.run(start())
