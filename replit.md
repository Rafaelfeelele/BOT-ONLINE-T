# Bot de Discord - Gerenciador de Inscrições para Sorteio

## Visão Geral
Bot completo do Discord para gerenciar inscrições de sorteios com validação de nomes, sistema de fichas extras baseado em cargos e tags do servidor.

## Status Atual
✅ Bot online e funcional
✅ 15 comandos sincronizados
✅ Banco de dados PostgreSQL configurado
✅ Todas as funcionalidades implementadas

## Estrutura do Projeto

```
.
├── bot.py              # Arquivo principal do bot com todos os comandos
├── database.py         # Gerenciamento do banco de dados PostgreSQL
├── validators.py       # Validação de nomes e hashtags
├── README.md          # Documentação do usuário
└── .env.example       # Exemplo de configuração
```

## Comandos Implementados

### Públicos (3)
- `/inscrever` - Inscrição com validação completa
- `/verificar` - Status e fichas do participante
- `/ajuda` - Lista de comandos

### Administrativos (12)
- `/hashtag` - Define hashtag oficial
- `/fichas` - Adiciona ficha a cargo
- `/tirar` - Remove ficha de cargo
- `/tag` - Configura tag do servidor
- `/lista` - Lista participantes
- `/exportar` - Exporta para arquivo
- `/atualizar` - Atualiza fichas
- `/remover` - Remove participante
- `/bloquear` - Adiciona à blacklist
- `/limpar` - Limpa com confirmação
- `/estatisticas` - Mostra stats
- `/anunciar` - Envia anúncios

## Banco de Dados

### Tabelas
1. **registrations** - Inscrições dos participantes
2. **config** - Configurações por servidor
3. **role_tickets** - Cargos com fichas extras
4. **blacklist** - Usuários bloqueados

## Sistema de Fichas
- 1 ficha base para todos
- +1 por cargo configurado
- +1 por tag do servidor (se ativada)

## Tecnologias
- Python 3.11
- discord.py 2.6.4
- PostgreSQL (asyncpg)
- Comandos slash nativos do Discord

## Mudanças Recentes
**27/10/2025** - Implementação completa
- Criado schema do banco de dados
- Implementados todos os 15 comandos
- Sistema de validação de nomes
- Sistema de fichas extras
- Blacklist e moderação
- Exportação de dados
- Bot online e funcional
