# att/app/config.py (SEM CORREÇÕES NESTE ARQUIVO)

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# --- FUNÇÕES DE CAMINHO FORAM REMOVIDAS ---
# get_base_path, BASE_PATH, e resource_path foram movidas para o main.py

class ConfigLoader:
    """
    Carrega e fornece acesso seguro às configurações do 'config.json'.
    Recebe os caminhos pré-definidos do main.py.
    """

    # --- MODIFICAÇÃO: __init__ agora recebe os caminhos ---
    def __init__(self, config_path: Path, db_path: Path, icons_path: Path, base_path: Path):
        self.config_path = config_path
        self.db_path = db_path
        self.icons_path = icons_path
        self.base_path = base_path
    # --- FIM DA MODIFICAÇÃO ---

        if not self.config_path.exists():
            raise FileNotFoundError(f"Arquivo de configuração não encontrado em: {self.config_path}")

        with open(self.config_path, 'r', encoding='utf-8') as f:
            self._config_data: Dict[str, Any] = json.load(f)

    # O resto das @properties continua o mesmo
    @property
    def salt(self) -> str:
        return self._config_data.get("SECURITY", {}).get("SALT", "m3u_s4l_s3cr3t0_p4r4_0_4pp")

    @property
    def admin_user(self) -> str:
        return self._config_data.get("SECURITY", {}).get("ADMIN_USER", "admin")

    @property
    def tolerancia_valor(self) -> float:
        return self._config_data.get("FISCAL_RULES", {}).get("TOLERANCIA_VALOR", 0.03)

    @property
    def cfop_sem_credito_icms(self) -> List[str]:
        return self._config_data.get("FISCAL_RULES", {}).get("CFOP_SEM_CREDITO_ICMS", [])

    @property
    def cfop_sem_credito_ipi(self) -> List[str]:
        return self._config_data.get("FISCAL_RULES", {}).get("CFOP_SEM_CREDITO_IPI", [])

    @property
    def theme_name(self) -> str:
        return self._config_data.get("UI_THEME", {}).get("THEME_NAME", "SuperModerno")

    @property
    def font_family(self) -> str:
        return self._config_data.get("UI_THEME", {}).get("FONT_FAMILY", "Segoe UI")

    @property
    def theme_definition(self) -> Dict[str, Any]:
        return self._config_data.get("UI_THEME", {}).get("THEME_DEFINITION", {})

    @property
    def btn_colors(self) -> Dict[str, Any]:
        return self._config_data.get("UI_THEME", {}).get("BTN_COLORS", {})

    @property
    def app_icon_path(self) -> Optional[str]:
        """Retorna o caminho completo para o ícone da aplicação."""
        icon_name = self._config_data.get("UI_THEME", {}).get("APP_ICON_NAME")
        if not icon_name:
            return None

        icon_path = self.icons_path / icon_name # Usa o icons_path injetado

        if not icon_path.exists():
            print(f"Aviso: Ícone da aplicação não encontrado em: {icon_path}")
            return None