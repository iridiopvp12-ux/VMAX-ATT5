# att/app/fiscal_logic.py

import logging
import time
import os
import xml.etree.ElementTree as ET
import pandas as pd
import numpy as np
import FreeSimpleGUI as sg
from pathlib import Path
from typing import List, Tuple, Any, Dict, Optional
# from app.utils import resource_path # Não utilizado neste arquivo

df_itens_global: Optional[pd.DataFrame] = None

class MultilineHandler(logging.Handler):
    """Handler do Logging para enviar logs para um elemento Multiline do PySimpleGUI."""
    def __init__(self, multiline_element: sg.Multiline):
        super().__init__()
        self.multiline = multiline_element

    def emit(self, record: logging.LogRecord) -> None:
        """Formata e envia o registro de log para o elemento Multiline."""
        msg = self.format(record)
        try:
            if self.multiline and self.multiline.Widget:
                self.multiline.update(f'{msg}\n', append=True, text_color_for_value='white')
        except Exception as e:
            print(f"Error updating GUI log: {e}")
            pass

def setup_logging(base_path: Path, multiline_element: Optional[sg.Multiline] = None, username: Optional[str] = None) -> Optional[Path]:
    logs_dir: Path = base_path / 'Logs_Analisador'
    log_filename_path: Optional[Path] = None
    try:
        logs_dir.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        log_filename = f'analise_{username or "unknown"}_{timestamp}.log'
        log_filename_path = logs_dir / log_filename
    except OSError as e:
        sg.popup_error(f"Não foi possível criar a pasta de logs.\nVerifique as permissões da pasta.\nCaminho: {logs_dir}\nErro: {e}", title="Erro de Log")
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    if logger.hasHandlers(): logger.handlers.clear()
    if log_filename_path:
        try:
            file_handler = logging.FileHandler(log_filename_path, encoding='utf-8')
            file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
        except IOError as e:
            sg.popup_error(f"Não foi possível escrever no arquivo de log: {e}", title="Erro de Log")
            log_filename_path = None
    if multiline_element:
        multiline_handler = MultilineHandler(multiline_element)
        multiline_formatter = logging.Formatter('[%(asctime)s] %(message)s', '%H:%M:%S')
        multiline_handler.setFormatter(multiline_formatter)
        logger.addHandler(multiline_handler)
    if username: logging.info(f"Usuário '{username}' iniciou a sessão no programa.")
    return log_filename_path

def extrair_dados_sped(caminho_arquivo_sped: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Lê o arquivo SPED e extrai dados dos registros C100 (cabeçalho) e C170 (itens).
    Usa o N_ITEM (Campo 2) do C170 como chave.
    
    Retorna:
        Tuple[pd.DataFrame, pd.DataFrame]: (df_sped_header, df_sped_itens)
    """
    logging.info('Lendo e processando arquivo SPED (C100 e C170)...')
    dados_completos = [] # Para os C100 (Cabeçalhos)
    dados_itens_sped = [] # Para os C170 (Itens)
    
    current_invoice_data: Dict[str, Any] = {}
    current_cfops: set[str] = set()
    current_chv: str = '' # Para ligar C170 ao C100
    
    try:
        with open(caminho_arquivo_sped, 'r', encoding='latin-1') as f:
            for linha in f:
                campos = linha.strip().split('|')
                reg_type = campos[1] if len(campos) > 1 else None
                
                if reg_type == 'C100':
                    # Salva a nota anterior (C100)
                    if current_invoice_data:
                        current_invoice_data['CFOP_SPED'] = '/'.join(sorted(list(current_cfops)))
                        dados_completos.append(current_invoice_data)
                        
                    # Reseta para a nova nota
                    current_cfops = set()
                    current_chv = ''
                    
                    if len(campos) > 27:
                        current_invoice_data = {
                            'CHV_NFE': campos[9], 'VL_DOC_SPED': campos[12], 
                            'ICMS_SPED': campos[22], 'ICMS_ST_SPED': campos[23], 
                            'IPI_SPED': campos[25], 'PIS_SPED': campos[26], 'COFINS_SPED': campos[27], 
                            'FCP_ST_SPED': '0,00', 'IPI_DEVOL_SPED': '0,00', 
                            'ICMS_SN_SPED': '0,00', 'ICMS_MONO_SPED': '0,00'
                        }
                        current_chv = campos[9] # Armazena a chave atual
                    else: 
                        current_invoice_data = {}
                        
                elif reg_type == 'C170' and current_invoice_data and current_chv:
                    # Adiciona CFOP ao set do cabeçalho (comportamento antigo)
                    if len(campos) > 11 and campos[11]: 
                        current_cfops.add(campos[11])
                    
                    # --- ALTERAÇÃO AQUI ---
                    # Salva os dados do item C170 usando o N_ITEM (Campo 2)
                    if len(campos) > 11:
                        dados_itens_sped.append({
                            'CHV_NFE': current_chv,        # Chave da Nota
                            'N_ITEM_SPED': campos[2],      # --- CAMPO CHAVE: NUM_ITEM (Campo 2) ---
                            'COD_PROD_SPED': campos[3],    # (Vamos manter para referência)
                            'CFOP_SPED_ITEM': campos[11]   # CFOP específico do item
                        })
                    # --- FIM DA ALTERAÇÃO ---
                        
    except Exception as e: raise Exception(f"Erro inesperado ao ler o arquivo SPED: {e}")
    
    # Salva a última nota processada
    if current_invoice_data:
        current_invoice_data['CFOP_SPED'] = '/'.join(sorted(list(current_cfops)))
        dados_completos.append(current_invoice_data)

    if not dados_completos: raise Exception("Nenhum registro C100 válido foi encontrado no SPED.")

    # --- Processa DataFrame de Cabeçalhos (igual antes) ---
    df_sped = pd.DataFrame(dados_completos)
    for col in ['VL_DOC_SPED', 'ICMS_SPED', 'ICMS_ST_SPED', 'IPI_SPED', 'PIS_SPED', 'COFINS_SPED', 'IPI_DEVOL_SPED', 'FCP_ST_SPED', 'ICMS_SN_SPED', 'ICMS_MONO_SPED']:
        df_sped[col] = pd.to_numeric(df_sped[col].str.replace(',', '.'), errors='coerce').fillna(0).round(2)
    df_sped = df_sped.fillna('')
    if 'CHV_NFE' in df_sped.columns: df_sped.drop_duplicates(subset=['CHV_NFE'], keep='first', inplace=True)

    # --- Processa DataFrame de Itens (com nova chave) ---
    df_sped_itens = pd.DataFrame(dados_itens_sped)
    if not df_sped_itens.empty:
        df_sped_itens = df_sped_itens.fillna('')
        # --- ALTERAÇÃO AQUI: Chave de duplicata agora é CHV_NFE + N_ITEM_SPED ---
        df_sped_itens.drop_duplicates(subset=['CHV_NFE', 'N_ITEM_SPED'], keep='first', inplace=True)
        logging.info(f"Encontrados {len(df_sped_itens)} registros de itens (C170) no SPED.")
    else:
        # Cria um DF vazio com as colunas esperadas
        # --- ALTERAÇÃO AQUI: Adiciona N_ITEM_SPED ---
        df_sped_itens = pd.DataFrame(columns=['CHV_NFE', 'N_ITEM_SPED', 'COD_PROD_SPED', 'CFOP_SPED_ITEM'])
        logging.warning("Nenhum registro de item (C170) foi processado no SPED.")
        
    return df_sped, df_sped_itens # Retorna os dois DataFrames

def processar_pasta_xml(pasta_xmls: Path, window: sg.Window) -> pd.DataFrame:
    logging.info('Lendo arquivos XML...')
    dados_totais: List[Dict[str, Any]] = []
    dados_itens: List[Dict[str, Any]] = []
    ns = {'nfe': 'http://www.portalfiscal.inf.br/nfe'}

    def get_text(element: Optional[ET.Element], path: str, default: str = '') -> str:
        if element is None: return default
        node = element.find(path, ns)
        return node.text if node is not None and node.text is not None else default

    def get_float(element: Optional[ET.Element], path: str, default: float = 0.0) -> float:
        if element is None: return default
        node = element.find(path, ns)
        try: return round(float(node.text.replace(',', '.')), 2) if node is not None and node.text else default
        except (ValueError, TypeError): return default
    
    try:
        lista_arquivos_xml = list(pasta_xmls.glob('*.xml')) + list(pasta_xmls.glob('*.XML'))
    except FileNotFoundError: raise Exception(f"A pasta de XMLs não foi encontrada: {pasta_xmls}")
    
    total_files = len(lista_arquivos_xml)
    logging.info(f"Encontrados {total_files} arquivos .xml para processar.")
    window.write_event_value('-PROGRESS_UPDATE-', (0, total_files))
    if not lista_arquivos_xml: raise Exception(f"Nenhum arquivo .xml encontrado na pasta '{pasta_xmls}'.")

    # --- INÍCIO CORREÇÃO 1: Adicionado set para pular XMLs com chave já processada ---
    chaves_processadas: set[str] = set()

    for i, arquivo in enumerate(lista_arquivos_xml):
        try:
            tree = ET.parse(str(arquivo))
            root = tree.getroot()
            inf_nfe = root.find('.//nfe:infNFe', ns)
            if inf_nfe is None: continue
            
            chave_nfe = inf_nfe.attrib.get('Id', '').replace('NFe', '')
            if not chave_nfe: continue

            # --- VERIFICAÇÃO DE XML DUPLICADO (MESMA CHAVE) ---
            if chave_nfe in chaves_processadas:
                logging.warning(f"XML duplicado (mesma chave) encontrado e ignorado: {arquivo.name} (Chave: {chave_nfe})")
                window.write_event_value('-PROGRESS_UPDATE-', (i + 1, total_files)) # Atualiza progresso mesmo se pular
                continue
            chaves_processadas.add(chave_nfe)
            # --- FIM DA VERIFICAÇÃO ---
            
            ide = inf_nfe.find('nfe:ide', ns)
            numero_nf = get_text(ide, 'nfe:nNF')
            cnpj_emitente = get_text(inf_nfe, 'nfe:emit/nfe:CNPJ', default=get_text(inf_nfe, 'nfe:emit/nfe:CPF'))
            
            icms_tot_element = root.find('.//nfe:ICMSTot', ns)
            dados_impostos: Dict[str, float] = {'VL_DOC_XML': 0.0, 'ICMS_XML': 0.0, 'ICMS_ST_XML': 0.0, 'IPI_XML': 0.0, 'IPI_DEVOL_XML': 0.0, 'FCP_ST_XML': 0.0}
            if icms_tot_element is not None:
                dados_impostos['VL_DOC_XML'] = get_float(icms_tot_element, 'nfe:vNF')
                dados_impostos['ICMS_XML'] = get_float(icms_tot_element, 'nfe:vICMS')
                dados_impostos['ICMS_ST_XML'] = get_float(icms_tot_element, 'nfe:vST')
                dados_impostos['IPI_XML'] = get_float(icms_tot_element, 'nfe:vIPI')
                dados_impostos['IPI_DEVOL_XML'] = get_float(icms_tot_element, 'nfe:vIPIDevol')
                dados_impostos['FCP_ST_XML'] = get_float(icms_tot_element, 'nfe:vFCPST')
                
            cfops_set: set[str] = set()
            icms_sn_total: float = 0.0
            icms_mono_total: float = 0.0
            
            for item in root.findall('.//nfe:det', ns):
                prod = item.find('nfe:prod', ns)
                imposto = item.find('nfe:imposto', ns)
                cfop_text = get_text(prod, 'nfe:CFOP'); cfops_set.add(cfop_text)
                
                cst_icms_xml = ''; vlr_bc_icms_xml = 0.0; p_icms_xml = 0.0
                icms_element = imposto.find('.//nfe:ICMS', ns) if imposto is not None else None
                if icms_element is not None:
                    icms_tag = icms_element.find('*', ns)
                    if icms_tag is not None:
                        cst_icms_xml = get_text(icms_tag, 'nfe:CST', default=get_text(icms_tag, 'nfe:CSOSN'))
                        vlr_bc_icms_xml = get_float(icms_tag, 'nfe:vBC')
                        p_icms_xml_raw = get_float(icms_tag, 'nfe:pICMS')
                        if p_icms_xml_raw > 0: p_icms_xml = p_icms_xml_raw / 100.0
                        
                if imposto is not None:
                    icms_sn_total += get_float(imposto, './/nfe:vCredICMSSN')
                    icms_mono_total += get_float(imposto, './/nfe:vICMSMono')
                    
                vlr_unit_base = get_float(prod, 'nfe:vUnCom'); quantidade = get_float(prod, 'nfe:qCom'); vlr_frete_item = get_float(prod, 'nfe:vFrete'); vlr_seguro_item = get_float(prod, 'nfe:vSeg'); vlr_desconto_item = get_float(prod, 'nfe:vDesc'); vlr_outras_desp = get_float(prod, 'nfe:vOutro')
                vlr_icms_item = get_float(imposto, './/nfe:vICMS'); vlr_icms_st_item = get_float(imposto, './/nfe:vICMSST'); vlr_fcp_st_item = get_float(imposto, './/nfe:vFCPST'); vlr_ipi_item = get_float(imposto, './/nfe:vIPI'); vlr_pis_item = get_float(imposto, './/nfe:vPIS'); vlr_cofins_item = get_float(imposto, './/nfe:vCOFINS')
                vlr_prod_calculado = round((vlr_unit_base * quantidade) + vlr_ipi_item + vlr_icms_st_item + vlr_fcp_st_item + vlr_frete_item + vlr_seguro_item - vlr_desconto_item + vlr_outras_desp, 2)
                
                item_data: Dict[str, Any] = {
                    'CHV_NFE': chave_nfe, 'CNPJ_EMITENTE': cnpj_emitente, 'N_ITEM': item.attrib.get('nItem', ''), 
                    'COD_PROD': get_text(prod, 'nfe:cProd'), 'DESC_PROD': get_text(prod, 'nfe:xProd'), 
                    'NCM': get_text(prod, 'nfe:NCM'), 'cBenef': get_text(prod, 'nfe:cBenef'), 
                    'CFOP': cfop_text, 'QTD': quantidade, 'UNID': get_text(prod, 'nfe:uCom'), 
                    'VLR_UNIT': vlr_unit_base, 'VLR_PROD': vlr_prod_calculado, 
                    'VLR_ICMS': vlr_icms_item, 'VLR_ICMS_ST': vlr_icms_st_item, 'VLR_FCP_ST': vlr_fcp_st_item, 
                    'VLR_IPI': vlr_ipi_item, 'VLR_PIS': vlr_pis_item, 'VLR_COFINS': vlr_cofins_item, 
                    'VLR_TOTAL_NF': dados_impostos['VL_DOC_XML'], 'CST_ICMS_XML': cst_icms_xml, 
                    'VLR_BC_ICMS_XML': vlr_bc_icms_xml, 'pICMS_XML': p_icms_xml
                }
                dados_itens.append(item_data)
                
            linha_completa: Dict[str, Any] = {
                'CHV_NFE': chave_nfe, 'NUM_NF': numero_nf, 'CNPJ_EMITENTE': cnpj_emitente, 
                'CFOP_XML': '/'.join(sorted(list(filter(None, cfops_set)))), 
                'ICMS_SN_XML': icms_sn_total, 'ICMS_MONO_XML': icms_mono_total
            }
            linha_completa.update(dados_impostos)
            dados_totais.append(linha_completa)
            
        except ET.ParseError: 
            logging.warning(f"Ignorando XML mal formatado: {arquivo.name}"); 
            window.write_event_value('-XML_PARSE_ERROR-', arquivo.name); 
            continue
        except Exception as e: 
            logging.error(f"Erro inesperado ao processar o XML {arquivo.name}: {e}"); 
            continue
        
        window.write_event_value('-PROGRESS_UPDATE-', (i + 1, total_files))

    if not dados_totais: raise Exception("Nenhum XML válido foi processado ou todos resultaram em erro.")

    # --- INÍCIO DA CORREÇÃO 1: Garantia de remoção de duplicatas ---
    
    logging.info("Processamento de XMLs concluído. Criando DataFrames e removendo duplicatas...")

    df_totais = pd.DataFrame(dados_totais)
    df_itens = pd.DataFrame(dados_itens) # Criamos o df de itens aqui

    # 1. Deduplicar o DataFrame de totais (df_xml)
    chaves_originais = df_totais.shape[0]
    df_totais.drop_duplicates(subset=['CHV_NFE'], keep='first', inplace=True)
    if df_totais.shape[0] < chaves_originais:
        logging.warning(f"Removidas {chaves_originais - df_totais.shape[0]} notas duplicadas (mesma CHV_NFE) dos totais.")

    # 2. Deduplicar o DataFrame de itens (Chave única = CHV_NFE + N_ITEM)
    itens_originais = df_itens.shape[0]
    df_itens.drop_duplicates(subset=['CHV_NFE', 'N_ITEM'], keep='first', inplace=True)
    if df_itens.shape[0] < itens_originais:
        logging.warning(f"Removidos {itens_originais - df_itens.shape[0]} itens duplicados (mesma CHV_NFE + N_ITEM).")
    
    # --- FIM DA CORREÇÃO 1 ---

    global df_itens_global
    df_itens_global = df_itens  # Atribui o DataFrame de itens JÁ LIMPO
    
    return df_totais # Retorna o DataFrame de totais JÁ LIMPO


def ler_regras_acumuladores(caminho_regras: Path) -> pd.DataFrame:
    logging.info('Lendo arquivo de regras de acumuladores...')
    try:
        dtype_map = {'CNPJ_CPF': str, 'CFOP': str, 'ACUMULADOR': str}
        if caminho_regras.suffix.lower() == '.csv': df = pd.read_csv(caminho_regras, dtype=dtype_map)
        elif caminho_regras.suffix.lower() in ['.xlsx', '.xls']:
            try: df = pd.read_excel(caminho_regras, sheet_name='CNPJ/CFOP (SPED)', dtype=dtype_map)
            except Exception: logging.warning("'CNPJ/CFOP (SPED)' sheet not found. Reading the first sheet."); df = pd.read_excel(caminho_regras, dtype=dtype_map)
        else: raise ValueError("Formato de arquivo de regras não suportado. Use .csv ou .xlsx/.xls")
        required_cols = ['CNPJ_CPF', 'CFOP', 'ACUMULADOR']
        df.columns = df.columns.str.strip() # Clean column names first
        if not all(col in df.columns for col in required_cols): raise ValueError(f"O arquivo de regras deve conter as colunas: {', '.join(required_cols)}. Colunas encontradas: {df.columns.tolist()}")
        for col in required_cols: df[col] = df[col].astype(str)
        df.dropna(subset=required_cols, inplace=True)
        if 'ACUMULADOR' in df.columns: df['ACUMULADOR'] = df['ACUMULADOR'].apply(lambda x: str(int(x)) if isinstance(x, (float, np.number)) and not pd.isna(x) and x == int(x) else str(x))
        duplicates = df.duplicated(subset=['CNPJ_CPF', 'CFOP'], keep=False)
        df.loc[duplicates, 'ACUMULADOR'] = 'REVISAR'
        df.drop_duplicates(subset=['CNPJ_CPF', 'CFOP'], keep='first', inplace=True)
        logging.info(f"Encontradas {len(df)} regras de acumuladores únicas.")
        return df
    except FileNotFoundError: raise Exception(f"Arquivo de regras não encontrado em: {caminho_regras}")
    except ImportError: sg.popup_error("A biblioteca 'openpyxl' (para .xlsx) ou 'xlrd' (para .xls) é necessária.\n\nInstale com:\npip install openpyxl xlrd", title="Dependência Faltando"); raise
    except Exception as e: logging.error(f"Erro ao processar o arquivo de regras: {e}"); raise

def check_cfop_status(row: pd.Series) -> str:
    """Verifica o status do CFOP a nível de CABEÇALHO (C100)."""
    xml_cfops_str, sped_cfops_str = str(row.get('CFOP_XML', '')), str(row.get('CFOP_SPED', ''))
    xml_cfops = set(filter(None, xml_cfops_str.split('/')))
    sped_cfops = set(filter(None, sped_cfops_str.split('/')))
    if not xml_cfops and not sped_cfops: return 'N/A'
    if not xml_cfops or not sped_cfops: return 'DIVERGENTE'
    if len(xml_cfops) == 1 and len(sped_cfops) == 1:
        xml_cfop = list(xml_cfops)[0]; sped_cfop = list(sped_cfops)[0]
        expected_sped_cfop = xml_cfop
        if xml_cfop.startswith('5'): expected_sped_cfop = '1' + xml_cfop[1:]
        elif xml_cfop.startswith('6'): expected_sped_cfop = '2' + xml_cfop[1:]
        elif xml_cfop.startswith('7'): expected_sped_cfop = '3' + xml_cfop[1:]
        return 'OK' if sped_cfop == expected_sped_cfop else 'DIVERGENTE'
    expected_sped_equivalents = set()
    for cfop in xml_cfops:
        if cfop.startswith('5'): expected_sped_equivalents.add('1' + cfop[1:])
        elif cfop.startswith('6'): expected_sped_equivalents.add('2' + cfop[1:])
        elif cfop.startswith('7'): expected_sped_equivalents.add('3' + cfop[1:])
        else: expected_sped_equivalents.add(cfop)
    if sped_cfops == expected_sped_equivalents: return 'OK (Múltiplos)'
    else: return 'REVISAR (Múltiplos)'


def calcular_status_geral(row: pd.Series) -> str:
    if row['SITUACAO_NOTA'] in ['FALTA XML', 'FALTA NO SPED']: return row['SITUACAO_NOTA']
    status_cols = [col for col in row.index if col.startswith('STATUS_')]
    all_status_values = row[status_cols].values
    if 'DIVERGENTE' in all_status_values: return 'DIVERGENTE'
    if 'REVISAR' in all_status_values or row['SITUACAO_NOTA'] == 'SEM CNPJ NO XML' or 'REVISAR (Múltiplos)' in all_status_values: return 'REVISAR'
    return 'OK'


def _executar_analise_detalhada_interna(df_itens_xml: pd.DataFrame, arquivo_excel_regras: Path) -> pd.DataFrame:
    """Função interna para cruzar o df_itens_xml com as regras detalhadas de NCM (PROCV)."""
    logging.info(f"Iniciando cruzamento detalhado com: {arquivo_excel_regras.name}")

    df_regras_detalhadas: Optional[pd.DataFrame] = None
    try:
        if not arquivo_excel_regras.exists():
            raise FileNotFoundError(f"Arquivo de regras detalhadas não encontrado: {arquivo_excel_regras}")

        try:
            # Vamos ler a 'Planilha1' do seu arquivo de regras
            df_regras_detalhadas = pd.read_excel(arquivo_excel_regras, sheet_name='Planilha1')
            logging.info("Arquivo de regras detalhadas (Planilha1) lido com sucesso.")
        except Exception as e:
            # Se 'Planilha1' falhar, tentamos ler a primeira aba disponível
            try:
                df_regras_detalhadas = pd.read_excel(arquivo_excel_regras)
                logging.warning(f"'Planilha1' não encontrada. Lendo a primeira aba do Excel.")
            except Exception as e_inner:
                raise ValueError(f"Erro ao ler o arquivo de regras Excel: {e_inner}")

        if df_regras_detalhadas is None:
             raise ValueError("Falha ao carregar df_regras_detalhadas.")

        # --- DEBUG LOG 1: Colunas Originais ---
        logging.info(f"[DEBUG] Colunas originais lidas das regras: {df_regras_detalhadas.columns.tolist()}")

        # Limpa os nomes das colunas (remove espaços em branco no início e no fim)
        df_regras_detalhadas.columns = df_regras_detalhadas.columns.str.strip()

        # --- DEBUG LOG 2: Colunas Após Limpeza ---
        logging.info(f"[DEBUG] Colunas das regras após limpeza (.strip()): {df_regras_detalhadas.columns.tolist()}")


        # Adiciona uma verificação melhor para a coluna NCM
        if 'NCM' not in df_regras_detalhadas.columns:
            raise ValueError("Coluna 'NCM' não encontrada no arquivo de regras detalhadas. Verifique o nome da coluna.")

        # --- LÓGICA DE CRUZAMENTO (PROCV/VLOOKUP) ---
        df_itens_xml['NCM'] = df_itens_xml['NCM'].astype(str).str.strip() # Limpa NCM do XML também
        df_regras_detalhadas['NCM'] = df_regras_detalhadas['NCM'].astype(str).str.strip() # Limpa NCM das regras também

        
        # --- INÍCIO DA CORREÇÃO 2: Remoção de NCMs duplicados das Regras ---
        # Verifica se há NCMs duplicados no arquivo de regras antes de fazer o merge
        # Se houver, mantém apenas a primeira ocorrência para evitar multiplicação de linhas
        if df_regras_detalhadas.duplicated(subset=['NCM']).any():
            logging.warning("NCMs duplicados encontrados no arquivo de regras detalhadas. Mantendo apenas a primeira ocorrência de cada NCM para evitar duplicação de itens.")
            df_regras_detalhadas.drop_duplicates(subset=['NCM'], keep='first', inplace=True)
            logging.info(f"Regras detalhadas deduplicadas. {len(df_regras_detalhadas)} regras únicas por NCM restantes.")
        # --- FIM DA CORREÇÃO 2 ---


        # Lista de colunas essenciais + MVA (USA OS NOMES EXATOS DO EXCEL)
        colunas_regras_para_usar = ['NCM', 'PRODUTO', 'ST', 'CST PIS/COFINS', 'MVA ORIGINAL']
        colunas_regras_existentes = [col for col in colunas_regras_para_usar if col in df_regras_detalhadas.columns]

        # --- DEBUG LOG 3: Colunas Selecionadas ---
        logging.info(f"[DEBUG] Colunas selecionadas das regras para o merge: {colunas_regras_existentes}")

        # Verifica se a coluna MVA ORIGINAL foi encontrada
        if 'MVA ORIGINAL' not in colunas_regras_existentes:
            logging.warning("Coluna 'MVA ORIGINAL' não foi encontrada após limpeza. Ela não será incluída no merge.")
        else:
            logging.info("Coluna 'MVA ORIGINAL' encontrada e será incluída no merge.")

        df_analise = pd.merge(
            df_itens_xml,
            df_regras_detalhadas[colunas_regras_existentes], # Usa apenas as colunas que existem
            on='NCM',  # Chave de cruzamento (NCM)
            how='left', # Mantém todos os itens do XML e traz as regras
            suffixes=('_XML', '_REGRA') # Renomeia colunas duplicadas
        )

        # --- DEBUG LOG 4: Colunas Após Merge ---
        logging.info(f"[DEBUG] Colunas no dataframe após o merge: {df_analise.columns.tolist()}")
        if 'MVA ORIGINAL' in df_analise.columns:
             logging.info("[DEBUG] Coluna 'MVA ORIGINAL' PRESENTE no dataframe após o merge.")
             # Mostra as primeiras 5 linhas da coluna MVA para ver se os valores vieram
             logging.info(f"[DEBUG] Primeiros valores de MVA ORIGINAL após merge:\n{df_analise['MVA ORIGINAL'].head().to_string()}")
        else:
             logging.warning("[DEBUG] Coluna 'MVA ORIGINAL' AUSENTE no dataframe após o merge. Verifique os NCMs.")


        # --- LÓGICA DE TRADUÇÃO PIS/COFINS (USA O NOME EXATO DO EXCEL) ---
        coluna_regras_pis_original = 'CST PIS/COFINS'

        if coluna_regras_pis_original in df_analise.columns:
            logging.info(f"Traduzindo a coluna '{coluna_regras_pis_original}'...")
            df_analise[coluna_regras_pis_original] = df_analise[coluna_regras_pis_original].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
            conditions = [
                df_analise[coluna_regras_pis_original] == '4',
                df_analise[coluna_regras_pis_original] == '6',
                df_analise[coluna_regras_pis_original] == '-'
            ]
            choices = [
                'MONOFÁSICO',
                'ALÍQUOTA 0',
                'NORMAL'
            ]
            df_analise['REGIME_PIS_COFINS'] = np.select(conditions, choices, default=df_analise[coluna_regras_pis_original])
            df_analise['REGIME_PIS_COFINS'] = df_analise['REGIME_PIS_COFINS'].fillna('N/A')
        else:
            logging.warning(f"Coluna '{coluna_regras_pis_original}' não encontrada no arquivo de regras. A tradução de PIS/COFINS será ignorada.")


        logging.info("Merge detalhado (PROCV por NCM) aplicado.")
        return df_analise

    except Exception as e:
        logging.error(f"Erro durante a análise detalhada interna: {e}")
        # Retorna o dataframe original se a análise detalhada falhar
        return df_itens_xml


def executar_analise_completa(
    caminho_sped: Path, pasta_xmls: Path, caminho_regras: Path, window: sg.Window, username: str,
    cfop_sem_credito_icms: List[str], cfop_sem_credito_ipi: List[str], tolerancia_valor: float,
    caminho_regras_detalhadas: Optional[Path] = None # <-- Argumento opcional
) -> None:
    
    global df_itens_global
    try:
        logging.info(f"Análise iniciada pelo usuário: {username}.")
        
        # --- ALTERADO: Recebe DF de cabeçalho e de itens ---
        df_sped, df_sped_itens = extrair_dados_sped(caminho_sped)
        
        df_xml = processar_pasta_xml(pasta_xmls, window) # <-- df_xml já vem limpo
        df_regras = ler_regras_acumuladores(caminho_regras)
        regras_map = df_regras.set_index(['CNPJ_CPF', 'CFOP'])['ACUMULADOR'].to_dict()

        def get_acumulador(row: pd.Series, regras_map: Dict[Tuple[str, str], str]) -> str:
            # (Esta função interna não muda)
            cnpj = row.get('CNPJ_EMITENTE', '')
            if not cnpj or pd.isna(cnpj): return ''
            cfops_str = str(row.get('CFOP_SPED', '')) if row.get('CFOP_SPED') else str(row.get('CFOP_XML', ''))
            cfops = set(filter(None, cfops_str.split('/')))
            found_acumuladores: set[str] = set()
            for cfop in cfops:
                acumulador = regras_map.get((str(cnpj), str(cfop)))
                if acumulador: found_acumuladores.add(acumulador)
            if not found_acumuladores: return ''
            elif 'REVISAR' in found_acumuladores or len(found_acumuladores) > 1: return 'REVISAR'
            else: return found_acumuladores.pop()

        logging.info('Cruzando dados SPED x XML (Cabeçalhos)...')
        df_recon = pd.merge(df_xml, df_sped, on='CHV_NFE', how='outer')

        # --- Lógica de status de cabeçalho (df_recon) - (Sem alterações) ---
        numeric_cols = ['VL_DOC_XML', 'VL_DOC_SPED', 'ICMS_XML', 'ICMS_SPED', 'ICMS_ST_XML', 'ICMS_ST_SPED', 'FCP_ST_XML', 'FCP_ST_SPED', 'ICMS_SN_XML', 'ICMS_SN_SPED', 'ICMS_MONO_XML', 'ICMS_MONO_SPED', 'IPI_XML', 'IPI_SPED', 'IPI_DEVOL_XML', 'IPI_DEVOL_SPED', 'PIS_SPED', 'COFINS_SPED']
        string_cols = [ 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'CFOP_XML', 'CFOP_SPED' ]
        for col in numeric_cols + string_cols:
            if col not in df_recon.columns: df_recon[col] = 0 if col in numeric_cols else ''
        df_recon[numeric_cols] = df_recon[numeric_cols].fillna(0).round(2)
        df_recon[string_cols] = df_recon[string_cols].fillna('')
        logging.info('Aplicando regras de acumuladores...')
        df_recon['ACUMULADOR'] = df_recon.apply(get_acumulador, axis=1, regras_map=regras_map)
        conditions_situacao = [(df_recon['VL_DOC_XML'] == 0) & (df_recon['VL_DOC_SPED'] > 0), (df_recon['VL_DOC_XML'] > 0) & (df_recon['VL_DOC_SPED'] == 0), (df_recon['VL_DOC_XML'] > 0) & (df_recon['VL_DOC_SPED'] > 0) & (df_recon['CNPJ_EMITENTE'] == '')]
        choices_situacao = ['FALTA XML', 'FALTA NO SPED', 'SEM CNPJ NO XML']
        df_recon['SITUACAO_NOTA'] = np.select(conditions_situacao, choices_situacao, default='OK')
        df_recon['ICMS_TOTAL_XML'] = (df_recon['ICMS_XML'] + df_recon['ICMS_SN_XML']).round(2)
        df_recon['IPI_TOTAL_XML'] = (df_recon['IPI_XML'] + df_recon['IPI_DEVOL_XML']).round(2)
        df_recon['STATUS_CFOP'] = df_recon.apply(check_cfop_status, axis=1) # <-- Este é o status do CABEÇALHO
        impostos_a_verificar = ['ICMS', 'ICMS_ST', 'IPI', 'FCP_ST', 'ICMS_MONO']
        for imposto in impostos_a_verificar:
            sped_col, status_col = f'{imposto}_SPED', f'STATUS_{imposto}'; xml_col = f'{imposto}_XML'; xml_total_col = f'{imposto}_TOTAL_XML' if imposto in ['ICMS', 'IPI'] else xml_col
            if sped_col not in df_recon.columns: df_recon[sped_col] = 0.0
            if xml_total_col not in df_recon.columns: df_recon[xml_total_col] = df_recon[xml_col] if xml_col in df_recon.columns else 0.0
            cond_cfop_sem_credito = pd.Series(False, index=df_recon.index)
            if imposto == 'ICMS' and cfop_sem_credito_icms: cond_cfop_sem_credito = df_recon['CFOP_SPED'].apply(lambda x: any(cfop in x.split('/') for cfop in cfop_sem_credito_icms))
            elif imposto == 'IPI' and cfop_sem_credito_ipi: cond_cfop_sem_credito = df_recon['CFOP_SPED'].apply(lambda x: any(cfop in x.split('/') for cfop in cfop_sem_credito_ipi))
            cond_valores_iguais = (df_recon[xml_total_col] - df_recon[sped_col]).abs() <= tolerancia_valor
            df_recon[status_col] = np.where(cond_valores_iguais | cond_cfop_sem_credito, 'OK', 'DIVERGENTE')
        cond_valor_divergente = (df_recon['VL_DOC_XML'] - df_recon['VL_DOC_SPED']).abs() > tolerancia_valor
        df_recon['STATUS_VALOR'] = np.where(cond_valor_divergente & (df_recon['SITUACAO_NOTA'] == 'OK'), 'DIVERGENTE', 'OK')
        df_recon['BC_PIS_COFINS_CALC'] = (df_recon['VL_DOC_XML'] - df_recon['ICMS_TOTAL_XML'] - df_recon['ICMS_ST_XML'] - df_recon['FCP_ST_XML'] - df_recon['IPI_TOTAL_XML']).round(2)
        df_recon['BC_PIS_COFINS_CALC'] = df_recon['BC_PIS_COFINS_CALC'].apply(lambda x: max(x, 0))
        df_recon['PIS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0165).round(2)
        df_recon['COFINS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0760).round(2)
        df_recon['STATUS_PIS'] = np.where((df_recon['PIS_CALC'] - df_recon['PIS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
        df_recon['STATUS_COFINS'] = np.where((df_recon['COFINS_CALC'] - df_recon['COFINS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
        status_cols_to_na = [col for col in df_recon.columns if col.startswith('STATUS_')]
        df_recon.loc[df_recon['SITUACAO_NOTA'] != 'OK', status_cols_to_na] = 'N/A'
        df_recon['STATUS_GERAL'] = df_recon.apply(calcular_status_geral, axis=1)


        caminho_saida = caminho_sped.parent / 'Relatorio_Conciliacao_Fiscal.xlsx'
        logging.info(f"Gerando relatório em Excel: {caminho_saida}")
        try:
            writer = pd.ExcelWriter(str(caminho_saida), engine='xlsxwriter')
        except ImportError:
            sg.popup_error("A biblioteca 'XlsxWriter' é necessária.\n\nInstale com:\npip install XlsxWriter", title="Dependência Faltando")
            raise ImportError("Dependência 'XlsxWriter' não encontrada.")
        workbook = writer.book
        # --- Definição dos formatos do Excel ---
        header_format = workbook.add_format({'bold': True, 'bg_color': '#2D3E50', 'font_color': '#FFFFFF', 'align': 'center', 'valign': 'vcenter', 'border': 1})
        currency_format = workbook.add_format({'num_format': 'R$ #,##0.00'})
        percent_format = workbook.add_format({'num_format': '0.00%'}) # Formato para pICMS
        number_format = workbook.add_format({'num_format': '0.00'}) # Formato para MVA (número normal)
        ok_format = workbook.add_format({'bg_color': '#C6EFCE', 'font_color': '#006100'})
        divergent_format_red = workbook.add_format({'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
        revisar_format = workbook.add_format({'bg_color': '#FFEB9C', 'font_color': '#9C6500'})
        multiple_cfop_format = workbook.add_format({'bg_color': '#FFFF00', 'bold': True}) # Amarelo para CFOPs múltiplos
        even_row_format = workbook.add_format({'bg_color': '#EDF2F7'}) # Cinza claro para linhas pares


        # --- GERAÇÃO DA ABA 'Conciliacao' (Sem alterações) ---
        colunas_relatorio = ['STATUS_GERAL', 'SITUACAO_NOTA', 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'ACUMULADOR', 'STATUS_VALOR', 'VL_DOC_XML', 'VL_DOC_SPED', 'STATUS_CFOP', 'CFOP_XML', 'CFOP_SPED', 'STATUS_ICMS', 'ICMS_TOTAL_XML', 'ICMS_SPED', 'STATUS_ICMS_ST', 'ICMS_ST_XML', 'ICMS_ST_SPED', 'STATUS_FCP_ST', 'FCP_ST_XML', 'FCP_ST_SPED', 'STATUS_IPI', 'IPI_TOTAL_XML', 'IPI_SPED', 'BC_PIS_COFINS_CALC', 'STATUS_PIS', 'PIS_CALC', 'PIS_SPED', 'STATUS_COFINS', 'COFINS_CALC', 'COFINS_SPED' ]
        df_recon_relatorio = df_recon[[col for col in colunas_relatorio if col in df_recon.columns]] 
        df_recon_relatorio.to_excel(writer, sheet_name='Conciliacao', index=False, startrow=1, header=False)
        worksheet_conciliacao = writer.sheets['Conciliacao']
        # (Formatação da aba 'Conciliacao' - sem alterações)
        for col_num, value in enumerate(df_recon_relatorio.columns.values): worksheet_conciliacao.write(0, col_num, value, header_format)
        for row_num in range(len(df_recon_relatorio)):
            if (row_num + 1) % 2 == 0: worksheet_conciliacao.set_row(row_num + 1, cell_format=even_row_format)
        status_geral_col_idx = df_recon_relatorio.columns.get_loc('STATUS_GERAL') if 'STATUS_GERAL' in df_recon_relatorio.columns else -1
        if status_geral_col_idx != -1:
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"OK"', 'format': ok_format})
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"REVISAR"', 'format': revisar_format})
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"DIVERGENTE"', 'format': divergent_format_red})
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA XML"', 'format': divergent_format_red})
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA NO SPED"', 'format': divergent_format_red})
            worksheet_conciliacao.conditional_format(1, status_geral_col_idx, len(df_recon_relatorio), status_geral_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"SEM CNPJ NO XML"', 'format': revisar_format})
        cfop_xml_idx = df_recon_relatorio.columns.get_loc('CFOP_XML') if 'CFOP_XML' in df_recon_relatorio.columns else -1
        cfop_sped_idx = df_recon_relatorio.columns.get_loc('CFOP_SPED') if 'CFOP_SPED' in df_recon_relatorio.columns else -1
        status_cfop_idx = df_recon_relatorio.columns.get_loc('STATUS_CFOP') if 'STATUS_CFOP' in df_recon_relatorio.columns else -1
        for index, row in df_recon_relatorio.iterrows():
            if cfop_xml_idx != -1 and '/' in str(row['CFOP_XML']): worksheet_conciliacao.write(index + 1, cfop_xml_idx, row['CFOP_XML'], multiple_cfop_format)
            if cfop_sped_idx != -1 and '/' in str(row['CFOP_SPED']): worksheet_conciliacao.write(index + 1, cfop_sped_idx, row['CFOP_SPED'], multiple_cfop_format)
            if status_cfop_idx != -1 and 'Múltiplos' in str(row['STATUS_CFOP']): format_to_use = revisar_format if 'REVISAR' in str(row['STATUS_CFOP']) else multiple_cfop_format; worksheet_conciliacao.write(index + 1, status_cfop_idx, row['STATUS_CFOP'], format_to_use)
        for i, col_name in enumerate(df_recon_relatorio.columns):
            if any(substring in col_name for substring in ['VL_', 'ICMS', 'IPI', 'PIS', 'COFINS', 'FCP', 'BC_']): worksheet_conciliacao.set_column(i, i, 18, currency_format)
            elif col_name == 'CHV_NFE': worksheet_conciliacao.set_column(i, i, 48)
            else: 
                try:
                    max_len = max(len(str(col_name)), df_recon_relatorio[col_name].astype(str).map(len).max()) + 2
                except:
                    max_len = len(str(col_name)) + 2
                worksheet_conciliacao.set_column(i, i, max_len)
        worksheet_conciliacao.freeze_panes(1, 0); worksheet_conciliacao.autofilter(0, 0, len(df_recon_relatorio), len(df_recon_relatorio.columns)-1)


        # --- PREPARAÇÃO DOS DADOS DOS ITENS (UNIFICADO) ---
        
        # df_itens_global já vem limpo da função processar_pasta_xml
        df_itens_final = df_itens_global.copy() if df_itens_global is not None else pd.DataFrame()

        # --- NOVO: Função para comparar CFOP a nível de item ---
        def check_item_cfop(row: pd.Series) -> str:
            xml_cfop = str(row.get('CFOP', '')) # CFOP do item no XML
            sped_item_cfop = str(row.get('CFOP_SPED_ITEM', '')) # CFOP do item no SPED
            
            if sped_item_cfop == 'N/A no SPED' or not sped_item_cfop:
                return 'REVISAR (Sem SPED)'
            if not xml_cfop:
                return 'REVISAR (Sem XML)'
            
            # Lógica de conversão 5xxx -> 1xxx, 6xxx -> 2xxx, 7xxx -> 3xxx
            expected_sped_cfop = xml_cfop
            if xml_cfop.startswith('5'): expected_sped_cfop = '1' + xml_cfop[1:]
            elif xml_cfop.startswith('6'): expected_sped_cfop = '2' + xml_cfop[1:]
            elif xml_cfop.startswith('7'): expected_sped_cfop = '3' + xml_cfop[1:]
            
            return 'OK' if sped_item_cfop == expected_sped_cfop else 'DIVERGENTE'

        # --- CRUZAMENTO DE ITENS (XML x SPED) ---
        if not df_itens_final.empty: # Só executa se houver itens do XML
            if not df_sped_itens.empty:
                logging.info("Cruzando itens do XML com itens do SPED (C170) usando N_ITEM...")
                
                # --- ALTERAÇÃO AQUI: Mudando a chave do merge ---
                df_itens_final = pd.merge(
                    df_itens_final, 
                    df_sped_itens, 
                    left_on=['CHV_NFE', 'N_ITEM'],      # Chave XML: Chave + N_ITEM (do <det nItem="1">)
                    right_on=['CHV_NFE', 'N_ITEM_SPED'], # Chave SPED: Chave + N_ITEM_SPED (do C170 Campo 2)
                    how='left'
                )
                # --- FIM DA ALTERAÇÃO ---
                
                # Limpa colunas desnecessárias do merge
                df_itens_final.drop(columns=['N_ITEM_SPED', 'COD_PROD_SPED'], inplace=True, errors='ignore')
                
                # Preenche CFOP_SPED_ITEM com 'N/A no SPED' se não for encontrado
                df_itens_final['CFOP_SPED_ITEM'] = df_itens_final['CFOP_SPED_ITEM'].fillna('N/A no SPED')
            else:
                logging.warning("Itens do SPED (C170) não encontrados. CFOP do item ficará como 'N/A'.")
                df_itens_final['CFOP_SPED_ITEM'] = 'N/A no SPED' # Cria a coluna de qualquer forma
            
            # --- Calcula o STATUS_CFOP a nível de item (lógica não muda) ---
            logging.info("Calculando status do CFOP a nível de item...")
            df_itens_final['STATUS_CFOP_ITEM'] = df_itens_final.apply(check_item_cfop, axis=1)
        
        # --- FIM DAS NOVAS ADIÇÕES ---


        # Roda a análise detalhada (PROCV por NCM) se o arquivo foi fornecido
        if caminho_regras_detalhadas and not df_itens_final.empty:
            logging.info("Iniciando análise detalhada opcional (PROCV)...")
            try:
                df_itens_final = _executar_analise_detalhada_interna(
                    df_itens_final,
                    caminho_regras_detalhadas
                )
            except Exception as e:
                logging.warning(f"Falha na análise detalhada opcional: {e}. As colunas da planilha de regras não serão adicionadas.")

        # Junta com dados da aba 'Conciliacao' (Acumulador, etc.)
        if not df_itens_final.empty and not df_recon.empty: 
            recon_cols_to_merge = ['CHV_NFE']
            optional_recon_cols = ['ACUMULADOR'] # Mantém só o Acumulador
            
            for col in optional_recon_cols:
                if col in df_recon.columns: recon_cols_to_merge.append(col)
            
            cols_to_drop_from_itens = [col for col in optional_recon_cols if col in df_itens_final.columns]
            if cols_to_drop_from_itens:
                df_itens_final = df_itens_final.drop(columns=cols_to_drop_from_itens)
            
            df_itens_final = pd.merge(df_itens_final, df_recon[recon_cols_to_merge], on='CHV_NFE', how='left')
            
            for col in optional_recon_cols:
                if col in df_itens_final.columns: df_itens_final[col] = df_itens_final[col].fillna('')

            if 'MVA ORIGINAL' in df_itens_final.columns:
                df_itens_final['MVA ORIGINAL'] = pd.to_numeric(df_itens_final['MVA ORIGINAL'], errors='coerce').fillna(0)


        # --- GERAÇÃO DA ABA 'Itens_XML' (REVISADA) ---
        if not df_itens_final.empty:
            logging.info("Gerando aba 'Itens_XML'...")
            
            # --- Colunas da aba de Itens (sem 'CFOP_SPED' e 'STATUS_CFOP' do cabeçalho) ---
            colunas_itens_xml = [
                'CHV_NFE', 'CNPJ_EMITENTE', 'ACUMULADOR', 'N_ITEM', 'COD_PROD',
                'DESC_PROD', 'NCM', 
                'CFOP',               # CFOP do Item (XML)
                'CFOP_SPED_ITEM',     # CFOP do Item (SPED C170)
                'STATUS_CFOP_ITEM',   # Status do Item (XML x C170)
                'cBenef', 'QTD', 'UNID', 'VLR_UNIT', 'VLR_PROD',
                'VLR_ICMS', 'VLR_BC_ICMS_XML', 'pICMS_XML', 
                'VLR_ICMS_ST', 'VLR_FCP_ST', 'VLR_IPI', 'VLR_PIS',
                'VLR_COFINS', 'VLR_TOTAL_NF'
            ]
            # --- FIM DA ALTERAÇÃO ---

            df_itens_aba = df_itens_final[[col for col in colunas_itens_xml if col in df_itens_final.columns]].copy()


            df_itens_aba.to_excel(writer, sheet_name='Itens_XML', index=False, startrow=1, header=False)
            worksheet_itens = writer.sheets['Itens_XML']
            for col_num, value in enumerate(df_itens_aba.columns.values):
                worksheet_itens.write(0, col_num, value, header_format)
            
            # --- Adiciona formatação condicional para STATUS_CFOP_ITEM ---
            try:
                status_item_col_idx = df_itens_aba.columns.get_loc('STATUS_CFOP_ITEM')
                worksheet_itens.conditional_format(1, status_item_col_idx, len(df_itens_aba), status_item_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"OK"', 'format': ok_format})
                worksheet_itens.conditional_format(1, status_item_col_idx, len(df_itens_aba), status_item_col_idx, {'type': 'cell', 'criteria': '==', 'value': '"DIVERGENTE"', 'format': divergent_format_red})
                worksheet_itens.conditional_format(1, status_item_col_idx, len(df_itens_aba), status_item_col_idx, {'type': 'cell', 'criteria': 'containing', 'value': 'REVISAR', 'format': revisar_format})
            except KeyError:
                logging.warning("Coluna 'STATUS_CFOP_ITEM' não encontrada para formatação.")
            # --- FIM DA FORMATAÇÃO ---

            for i, col_name in enumerate(df_itens_aba.columns):
                if 'VLR_' in col_name:
                    worksheet_itens.set_column(i, i, 15, currency_format)
                elif col_name == 'pICMS_XML':
                    worksheet_itens.set_column(i, i, 10, percent_format)
                else:
                    try:
                        max_len = max(len(str(col_name)), df_itens_aba[col_name].astype(str).map(len).max()) + 2
                    except: 
                        max_len = len(str(col_name)) + 2
                    width = 48 if col_name == 'CHV_NFE' else max_len
                    worksheet_itens.set_column(i, i, width)

            worksheet_itens.freeze_panes(1, 0)
            worksheet_itens.autofilter(0, 0, len(df_itens_aba), len(df_itens_aba.columns)-1)

        # --- GERAÇÃO DA ABA 'Aliquota_XML' (Sem alterações) ---
        if not df_itens_final.empty:
            logging.info("Gerando aba 'Aliquota_XML'...")
            colunas_aliquota_xml = ['COD_PROD', 'DESC_PROD', 'NCM', 'CFOP',
                                    'CST_ICMS_XML', 'VLR_BC_ICMS_XML', 'pICMS_XML', 
                                    'PRODUTO', 'ST', 'REGIME_PIS_COFINS', 'MVA ORIGINAL'] 
            df_aliquota_aba = df_itens_final[[col for col in colunas_aliquota_xml if col in df_itens_final.columns]].copy() 
            rename_map = {
                'pICMS_XML': 'Aliquota ICMS (XML)',
                'PRODUTO': 'Produto (Regra)',
                'REGIME_PIS_COFINS': 'Regime PIS/COFINS (Regra)',
                'MVA ORIGINAL': 'MVA Original (Regra)'
            }
            actual_rename_map = {k: v for k, v in rename_map.items() if k in df_aliquota_aba.columns}
            df_aliquota_aba.rename(columns=actual_rename_map, inplace=True)
            df_aliquota_aba.to_excel(writer, sheet_name='Aliquota_XML', index=False, startrow=1, header=False)
            worksheet_aliquota = writer.sheets['Aliquota_XML']
            for col_num, value in enumerate(df_aliquota_aba.columns.values):
                worksheet_aliquota.write(0, col_num, value, header_format)
            for i, col_name in enumerate(df_aliquota_aba.columns):
                if col_name == 'Aliquota ICMS (XML)':
                    worksheet_aliquota.set_column(i, i, 18, percent_format)
                elif col_name == 'MVA Original (Regra)':
                    worksheet_aliquota.set_column(i, i, 15, number_format)
                elif col_name == 'VLR_BC_ICMS_XML':
                    worksheet_aliquota.set_column(i, i, 18, currency_format)
                else:
                    try:
                        max_len = max(len(str(col_name)), df_aliquota_aba[col_name].astype(str).map(len).max()) + 2 
                    except:
                        max_len = len(str(col_name)) + 2
                    worksheet_aliquota.set_column(i, i, max_len)
            worksheet_aliquota.freeze_panes(1, 0)
            worksheet_aliquota.autofilter(0, 0, len(df_aliquota_aba), len(df_aliquota_aba.columns)-1)

        # --- GERAÇÃO DA ABA 'Resumo_Status' (sem mudanças) ---
        if not df_recon.empty:
            resumo_status = {}
            colunas_status_resumo = [col for col in df_recon.columns if 'STATUS_' in col] + ['SITUACAO_NOTA']
            for col in colunas_status_resumo:
                if col in df_recon.columns: resumo_status[col] = df_recon[col].value_counts().to_dict()
            df_resumo = pd.DataFrame.from_dict(resumo_status, orient='index').fillna(0).astype(int)
            df_resumo.index.name = "Verificação"; status_cols_order = ['OK', 'DIVERGENTE', 'REVISAR', 'N/A', 'FALTA XML', 'FALTA NO SPED', 'SEM CNPJ NO XML']
            cols_to_show = [col for col in status_cols_order if col in df_resumo.columns]
            df_resumo = df_resumo.reindex(columns=cols_to_show).fillna(0)
            df_resumo.to_excel(writer, sheet_name='Resumo_Status', header=True)
            worksheet_resumo = writer.sheets['Resumo_Status']
            for col_num, value in enumerate(df_resumo.reset_index().columns.values): worksheet_resumo.write(0, col_num, value, header_format)
            worksheet_resumo.set_column('A:A', 20); worksheet_resumo.set_column('B:H', 15); worksheet_resumo.freeze_panes(1, 0)


        total_problemas = 0
        if 'STATUS_GERAL' in df_recon.columns:
            total_problemas = (df_recon['STATUS_GERAL'] != 'OK').sum()

        writer.close() 
        logging.info("Relatório Excel gerado com sucesso.")
        window.write_event_value('-THREAD_DONE-', (caminho_saida, total_problemas))

    except Exception as e:
        logging.exception("Ocorreu uma falha crítica na análise.")
        try:
            if 'writer' in locals() and writer is not None and hasattr(writer, 'close') and not writer.closed:
                writer.close()
        except Exception as close_e:
            logging.error(f"Erro ao tentar fechar o ExcelWriter após falha: {close_e}")
        window.write_event_value('-THREAD_ERROR-', str(e))