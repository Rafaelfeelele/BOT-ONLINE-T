# Bot de Discord - Gerenciador de Inscrições para Sorteio

Bot completo para gerenciar inscrições de sorteios no Discord com sistema de fichas extras baseado em cargos e tags.

## Funcionalidades

### Comandos Públicos
- `/inscrever` - Inscrição no sorteio com validação de nome real
- `/verificar` - Verificar status de inscrição e fichas
- `/ajuda` - Lista de comandos disponíveis

### Comandos Administrativos
- `/hashtag` - Define hashtag oficial do sorteio
- `/fichas` - Adiciona ficha extra a um cargo
- `/tirar` - Remove ficha extra de um cargo
- `/tag` - Ativa/desativa verificação de tag do servidor
- `/lista` - Lista todos os participantes
- `/exportar` - Exporta lista em arquivo
- `/atualizar` - Atualiza fichas dos participantes
- `/remover` - Remove um participante específico
- `/bloquear` - Bloqueia usuário de se inscrever
- `/limpar` - Limpa inscrições (com confirmação)
- `/estatisticas` - Exibe estatísticas do sorteio
- `/anunciar` - Envia anúncios com embed

## Sistema de Fichas

- **1 ficha base** - Todos os participantes recebem
- **+1 ficha por cargo** - Configurado via `/fichas`
- **+1 ficha por tag** - Se usar a tag do servidor (configurado via `/tag`)

## Validações

- ✅ Nomes reais obrigatórios (sem números)
- ✅ Hashtag validada
- ✅ Sem duplicatas (mesma conta ou mesmo nome)
- ✅ Blacklist para usuários bloqueados
- ✅ Mensagens de erro visíveis apenas para quem executou (ephemeral)

## Configuração

1. Crie um bot no [Discord Developer Portal](https://discord.com/developers/applications)
2. Ative as seguintes Privileged Gateway Intents:
   - SERVER MEMBERS INTENT
   - MESSAGE CONTENT INTENT
3. Convide o bot para seu servidor com permissões de Administrador
4. Configure a variável de ambiente `DISCORD_BOT_TOKEN`
5. Execute o bot

## Tecnologias

- Python 3.11
- discord.py 2.6.4
- PostgreSQL (asyncpg)
- Sistema de comandos slash
