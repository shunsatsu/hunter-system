"""Catálogo de textos em português brasileiro."""

MESSAGES: dict[str, str] = {
    # Aplicativo
    "app.title": "SYSTEM — Hunter Development Platform",
    "app.brand": "[ SISTEMA ]",
    "app.already_running": "O SYSTEM já está aberto. Use a janela existente.",
    "app.data_dir_error": "Não foi possível preparar a pasta de dados:\n{detail}",
    "app.starting": "Inicializando o Sistema…",
    "app.ready": "Sistema pronto.",
    "app.db_created": "Banco de dados criado. Bem-vindo ao Sistema.",
    "app.db_migrated": "Banco de dados atualizado para a versão {version}.",
    "app.settings_warning": "Aviso de configuração: {detail}",
    # Erros
    "error.title": "Erro",
    "error.unexpected": (
        "Ocorreu um erro inesperado. Os detalhes técnicos foram registrados em:\n{log}"
    ),
    "error.startup_failed": "O Sistema não pôde iniciar:\n\n{detail}",
    "error.corrupt_title": "Banco de dados danificado",
    "error.corrupt_ask_restore": (
        "{detail}\n\nDeseja escolher um backup para restaurar agora?"
    ),
    # Navegação
    "nav.dashboard": "Painel",
    "nav.character": "Personagem",
    "nav.missions": "Missões",
    "nav.skills": "Habilidades",
    "nav.disciplines": "Disciplinas",
    "nav.history": "Histórico",
    "nav.backup": "Backup",
    "nav.settings": "Configurações",
    # Placeholders
    "placeholder.text": "Esta área chega na Fase {phase}.\n\n{description}",
    "placeholder.character": "Perfil do personagem, Despertar, atributos, XP, níveis e rank.",
    "placeholder.missions": "Missões diárias, principais e secundárias.",
    "placeholder.skills": "Habilidades, estados e, depois, a árvore visual.",
    "placeholder.disciplines": "Disciplinas expansíveis e progressão por disciplina.",
    "placeholder.history": "Linha do tempo de evolução do personagem.",
    # Painel
    "dashboard.title": "Estado do Sistema",
    "dashboard.subtitle": "Fundação: banco, integridade, auditoria e backups.",
    "dashboard.app_version": "Versão do aplicativo",
    "dashboard.schema": "Versão do banco",
    "dashboard.schema_value": "v{current} (mais recente: v{latest})",
    "dashboard.integrity": "Integridade do banco",
    "dashboard.audit": "Cadeia de auditoria",
    "dashboard.audit_ok": "Íntegra — {count} registro(s)",
    "dashboard.audit_bad": "{count} problema(s) encontrado(s)",
    "dashboard.last_backup": "Último backup",
    "dashboard.no_backup": "Nenhum backup ainda",
    "dashboard.data_dir": "Pasta de dados",
    "dashboard.ok": "OK",
    "dashboard.problem": "Problema detectado",
    "dashboard.loading": "Carregando…",
    "dashboard.recent": "Eventos recentes",
    # Backup
    "backup.title": "Backup e restauração",
    "backup.subtitle": (
        "Cada backup guarda o banco e os anexos num único arquivo .zip, com verificação de integridade."
    ),
    "backup.col.date": "Data",
    "backup.col.reason": "Motivo",
    "backup.col.schema": "Banco",
    "backup.col.size": "Tamanho",
    "backup.col.status": "Situação",
    "backup.reason.manual": "Manual",
    "backup.reason.auto": "Automático",
    "backup.reason.pre-migration": "Antes de atualização",
    "backup.reason.pre-restore": "Antes de restauração",
    "backup.status.ok": "Legível",
    "backup.status.invalid": "Inválido: {detail}",
    "backup.create": "Criar backup agora",
    "backup.restore": "Restaurar selecionado…",
    "backup.restore_file": "Restaurar de arquivo…",
    "backup.open_folder": "Abrir pasta de backups",
    "backup.created": "Backup criado: {name}",
    "backup.working": "Trabalhando…",
    "backup.confirm_title": "Confirmar restauração",
    "backup.confirm_text": (
        "Restaurar o backup de {date}?\n\n"
        "Banco: v{schema} · Anexos: {attachments} · Motivo: {reason}\n\n"
        "Os dados atuais serão SUBSTITUÍDOS pelos do backup. Antes disso, o Sistema "
        "cria automaticamente um backup de segurança do estado atual."
    ),
    "backup.restored": "Backup restaurado com sucesso.",
    "backup.restored_safety": "Backup de segurança do estado anterior: {name}",
    "backup.restored_raw": "Os arquivos anteriores foram preservados em: {path}",
    "backup.pick_file": "Escolher backup",
    "backup.file_filter": "Backups do SYSTEM (*.zip)",
    # Configurações
    "settings.title": "Configurações",
    "settings.subtitle": "Preferências guardadas neste computador.",
    "settings.section.visual": "Experiência visual",
    "settings.animations": "Ativar animações",
    "settings.reduce_effects": "Reduzir efeitos visuais (brilho e transparências)",
    "settings.section.backup": "Backup",
    "settings.auto_backup": "Criar backup automático uma vez por dia (ao abrir o Sistema)",
    "settings.retention": "Quantidade de backups automáticos mantidos",
    "settings.retention_hint": "Backups manuais e de segurança nunca são apagados automaticamente.",
    "settings.save": "Salvar",
    "settings.saved": "Configurações salvas.",
}
