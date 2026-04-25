import time
import threading
import csv
import re
from datetime import datetime
import tkinter as tk
import numpy as np
import cv2
import mss
import pygame
import pytesseract
import os

# ==========================================
# CONFIGURAÇÕES OBRIGATÓRIAS E CAMINHOS
# ==========================================
pytesseract.pytesseract.tesseract_cmd = r"E:\Arquivos e Programas\TesseractOCR\tesseract.exe"

# AJUSTE AQUI O CAMINHO DA SUA VAULT DO OBSIDIAN
OBSIDIAN_VAULT_PATH = r"E:\MeuCerebroDigital\Treinos" # Exemplo
OBSIDIAN_FOLDER = "Aimlabs_Stats"

class MetronomoDinamico:
    def __init__(self):
        # Variáveis de Hardware
        self.bpm = 120
        self.dpi = 800
        self.polling_rate_real = 0
        self.polling_rate_config = 4000
        
        self.running = True
        self.csv_file = "historico_treino.csv"
        
        # Cria pastas do Obsidian se configurado
        self._setup_obsidian()
        
        # Inicializa Pygame para o áudio de baixíssima latência
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.mixer.init()
        # Cria um "beep" sintetizado usando numpy para não depender de arquivos .wav externos
        self.som_click = self._criar_beep(frequencia=1000, duracao_ms=50)
        
        # Controle de cooldown do OCR (evita ler a mesma tela de resultados várias vezes)
        self.ultimo_resultado_time = 0
        
        # ==========================================
        # INTERFACE GRÁFICA (Tkinter)
        # ==========================================
        self.root = tk.Tk()
        self.root.title("Metrônomo Otimizado")
        self.root.overrideredirect(True) # Remove as bordas da janela
        self.root.attributes("-topmost", True) # Sempre no topo (Always on top)
        self.root.attributes("-transparentcolor", "black") # Fundo preto fica transparente
        self.root.geometry("+50+50") 
        self.root.configure(bg="black")
        
        # Label BPM
        self.label_bpm = tk.Label(self.root, text=f"BPM: {self.bpm}", 
                                  font=("Consolas", 20, "bold"), fg="#00FF00", bg="black")
        self.label_bpm.pack(pady=5)

        # Campos de Hardware (DPI/Polling)
        self.frame_hw = tk.Frame(self.root, bg="black")
        self.frame_hw.pack()
        
        tk.Label(self.frame_hw, text="DPI:", fg="gray", bg="black", font=("Arial", 8)).grid(row=0, column=0)
        self.ent_dpi = tk.Entry(self.frame_hw, width=5, bg="#111", fg="white", borderwidth=0)
        self.ent_dpi.insert(0, "800")
        self.ent_dpi.grid(row=0, column=1, padx=2)

        tk.Label(self.frame_hw, text="Hz:", fg="gray", bg="black", font=("Arial", 8)).grid(row=0, column=2)
        self.ent_hz = tk.Entry(self.frame_hw, width=5, bg="#111", fg="white", borderwidth=0)
        self.ent_hz.insert(0, "4000")
        self.ent_hz.grid(row=0, column=3, padx=2)

        self.label_hz_real = tk.Label(self.root, text="Polling Real: Medindo...", 
                                      font=("Arial", 8, "italic"), fg="cyan", bg="black")
        self.label_hz_real.pack()

        # Atalho para fechar o programa facilmente
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        
        # ==========================================
        # THREADS
        # ==========================================
        self.thread_audio = threading.Thread(target=self._loop_audio, daemon=True)
        self.thread_visao = threading.Thread(target=self._loop_visao, daemon=True)

    def _criar_beep(self, frequencia, duracao_ms):
        """Gera um som de beep em tempo de execução para o metrônomo"""
        sample_rate = 44100
        duracao_seg = duracao_ms / 1000.0
        t = np.linspace(0, duracao_seg, int(sample_rate * duracao_seg), False)
        onda = np.sin(frequencia * t * 2 * np.pi)
        # Converte para o formato 16-bit aceito pelo pygame
        audio_array = np.int16(onda * 32767).reshape(-1, 1)
        return pygame.sndarray.make_sound(audio_array)

    def _setup_obsidian(self):
        """Cria a estrutura de pastas na Vault do Obsidian"""
        if os.path.exists(OBSIDIAN_VAULT_PATH):
            path = os.path.join(OBSIDIAN_VAULT_PATH, OBSIDIAN_FOLDER)
            if not os.path.exists(path):
                os.makedirs(path)
            self.obsidian_active = True
        else:
            self.obsidian_active = False

    def _medir_polling(self):
        """Mede o Polling Rate real contando eventos de movimento do mouse"""
        print("[CALIBRAGEM] Movimente o mouse rapidamente para medir o Polling Rate...")
        eventos = 0
        start = time.time()
        
        # Pega posição inicial
        import ctypes
        user32 = ctypes.windll.user32
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        last_pos = (pt.x, pt.y)

        while time.time() - start < 2.0:
            user32.GetCursorPos(ctypes.byref(pt))
            current_pos = (pt.x, pt.y)
            if current_pos != last_pos:
                eventos += 1
                last_pos = current_pos
            time.sleep(0.0001) # Amostragem ultra rápida
            
        self.polling_rate_real = int(eventos / 2.0)
        print(f"[CALIBRAGEM] Polling Rate Real Detectado: ~{self.polling_rate_real}Hz")
        self.label_hz_real.config(text=f"Polling Real: ~{self.polling_rate_real}Hz")

    def iniciar(self):
        """Inicia as threads e a interface gráfica"""
        # Calibragem de Polling em thread separada para não travar a GUI
        threading.Thread(target=self._medir_polling, daemon=True).start()

        # Prepara o arquivo CSV com cabeçalhos se ele não existir
        try:
            with open(self.csv_file, mode='x', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Timestamp", "BPM_Usado", "Score", "Accuracy", "DPI", "Polling_Config"])
        except FileExistsError:
            pass

        # Inicia o processamento paralelo
        self.thread_audio.start()
        self.thread_visao.start()
        
        # Mantém a GUI atualizando (loop principal da aplicação)
        self._atualizar_gui()
        self.root.mainloop()
        self.running = False # Ao fechar a GUI, encerra as threads

    def _atualizar_gui(self):
        """Atualiza o valor do BPM na tela"""
        self.label_bpm.config(text=f"BPM: {self.bpm}")
        if self.running:
            self.root.after(100, self._atualizar_gui) # Atualiza a cada 100ms

    def _loop_audio(self):
        """Thread isolada de altíssima prioridade para manter o ritmo sem travar o PC"""
        while self.running:
            start_time = time.perf_counter()
            self.som_click.play()
            
            # Cálculo dinâmico do intervalo, respondendo instantaneamente a mudanças na variável self.bpm
            intervalo = 60.0 / self.bpm
            
            # Sleep com "busy wait" no final para extrema precisão (evita a imprecisão do sleep nativo do Windows)
            decorrido = 0
            while decorrido < intervalo:
                if not self.running:
                    break
                # Se faltar mais de 2ms, dorme. Se faltar menos, roda o while solto (busy wait) para precisão de microsegundos
                falta = intervalo - decorrido
                if falta > 0.002:
                    time.sleep(0.001)
                decorrido = time.perf_counter() - start_time

    def _loop_visao(self):
        """Thread de Visão Computacional otimizada usando MSS e Gatilho Inteligente"""
        with mss.mss() as sct:
            # Obtém a resolução do monitor primário dinamicamente
            monitor = sct.monitors[1] 
            w, h = monitor["width"], monitor["height"]
            
            # ROI SIDEBAR ESQUERDA - Captura PRECISÃO, PONTUAÇÃO, ACERTOS
            # Calibrado com as imagens reais do Aimlabs (Gridshot 3x3).
            # Essa área é visível tanto na aba "ANÁLISE PREMIUM" quanto "RESULTADOS",
            # então o OCR funciona IMEDIATAMENTE ao fim da rodada sem clique manual.
            roi_resultados = {
                "top": monitor["top"] + int(h * 0.15),
                "left": monitor["left"] + int(w * 0.01),
                "width": int(w * 0.26),
                "height": int(h * 0.18)
            }
            
            # ROI GATILHO - Pixel no centro-topo da tela
            # Durante gameplay: tela 3D colorida (alvos, cenário azul claro).
            # Na tela de resultados: fundo teal escuro homogêneo (#0D1B2A).
            # Detecta a transição gameplay -> resultados pela mudança de cor.
            roi_gatilho = {
                "top": monitor["top"] + int(h * 0.05),
                "left": monitor["left"] + int(w * 0.28),
                "width": 80,
                "height": 40
            }

            while self.running:
                # Impede leituras múltiplas da mesma tela de resultados (cooldown de 6 segundos)
                if time.time() - self.ultimo_resultado_time > 6.0:
                    
                    # 1. GATILHO DE OTIMIZAÇÃO (CPU ultraleve)
                    # Tira um print de 50x50 pixels apenas para avaliar a cor predominante
                    img_gatilho = np.array(sct.grab(roi_gatilho))
                    cor_media = img_gatilho.mean(axis=(0, 1)) # Retorna [B, G, R, Alpha]
                    
                    # Heurística calibrada: O tema do Aimlabs usa fundo teal escuro
                    # (#0D1B2A aprox = B~42, G~27, R~13). Durante gameplay a tela é
                    # muito mais clara/colorida. Se os 3 canais estão abaixo de 60
                    # e o azul (B) é levemente dominante, estamos na tela de resultados.
                    b, g, r = cor_media[0], cor_media[1], cor_media[2]
                    tela_resultados = (b < 60 and g < 45 and r < 35 and b > g > r)
                    if tela_resultados:
                        
                        # 2. CAPTURA INTELIGENTE (Sidebar esquerda com stats)
                        img_roi = np.array(sct.grab(roi_resultados))
                        
                        # Pré-processamento otimizado para texto cyan/branco em fundo escuro
                        gray = cv2.cvtColor(img_roi, cv2.COLOR_BGRA2GRAY)
                        # Threshold adaptativo para capturar texto claro no fundo teal
                        _, thresh = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY)
                        # Upscale 2x para melhorar OCR em texto pequeno da sidebar
                        thresh = cv2.resize(thresh, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                        
                        # 3. OCR COM PYTESSERACT
                        # --psm 6 assume um bloco uniforme de texto
                        texto_ocr = pytesseract.image_to_string(thresh, config='--psm 6 -l por+eng')
                        
                        score, accuracy = self._processar_texto(texto_ocr)
                        
                        if score and accuracy:
                            print(f"[RESULTADO LIDO] Score: {score} | Accuracy: {accuracy}%")
                            
                            bpm_usado = self.bpm
                            
                            # 4. REGRA DE NEGÓCIO (Auto-Ajuste)
                            if accuracy == 100:
                                self.bpm += 5
                            elif accuracy < 97:
                                self.bpm -= 3
                            
                            # Atualiza timestamp para evitar dupla captura
                            self.ultimo_resultado_time = time.time()
                            print(f"[METRÔNOMO] Novo BPM ajustado: {self.bpm}")
                            
                            # 5. LOG DE DADOS (CSV e OBSIDIAN)
                            agora = datetime.now()
                            timestamp = agora.strftime("%Y-%m-%d %H:%M:%S")
                            
                            # Pega valores atuais da GUI (DPI/Polling)
                            dpi_atual = self.ent_dpi.get()
                            hz_atual = self.ent_hz.get()

                            # Salva no CSV
                            with open(self.csv_file, mode='a', newline='') as f:
                                writer = csv.writer(f)
                                writer.writerow([timestamp, bpm_usado, score, accuracy, dpi_atual, hz_atual])
                            
                            # Salva no Obsidian
                            self._salvar_obsidian(timestamp, bpm_usado, score, accuracy, dpi_atual, hz_atual)
                
    def _salvar_obsidian(self, timestamp, bpm, score, acc, dpi, hz):
        """Cria/Atualiza nota no Obsidian com metadados para Dataview"""
        if not self.obsidian_active:
            return

        hoje = datetime.now().strftime("%Y-%m-%d")
        nome_arquivo = f"Sessao_Aimlabs_{hoje}.md"
        caminho_nota = os.path.join(OBSIDIAN_VAULT_PATH, OBSIDIAN_FOLDER, nome_arquivo)
        
        # Conteúdo da linha da tabela
        linha_tabela = f"| {timestamp[11:]} | {bpm} | {score} | {acc}% | {dpi} | {hz}Hz |\n"
        
        if not os.path.exists(caminho_nota):
            # Cria cabeçalho YAML para Dataview
            header = (
                "---\n"
                f"data: {hoje}\n"
                "tipo: treino_mira\n"
                f"mouse: M900 Pro\n"
                "---\n\n"
                f"# Treino de Mira - {hoje}\n\n"
                "| Hora | BPM | Score | Precisão | DPI | Polling |\n"
                "| --- | --- | --- | --- | --- | --- |\n"
            )
            with open(caminho_nota, "w", encoding="utf-8") as f:
                f.write(header + linha_tabela)
        else:
            with open(caminho_nota, "a", encoding="utf-8") as f:
                f.write(linha_tabela)

    def _processar_texto(self, texto):
        """Extrai Score e Accuracy via Expressão Regular do texto sujo do OCR"""
        score = None
        accuracy = None
        
        # Procura PONTUAÇÃO ou PONTUACAO (sem acento, OCR pode errar) seguido de número
        match_score = re.search(
            r'(?:PONTUA[ÇC][ÃA]O|Score)\s*[\n:]?\s*(\d+)', 
            texto, re.IGNORECASE
        )
        if match_score:
            score = int(match_score.group(1))
        
        # Procura padrão XX.X% ou XX% (ex: 99.2%, 100%)
        match_acc = re.search(r'(\d{1,3}[\.,]?\d?)\s*%', texto)
        if match_acc:
            val = match_acc.group(1).replace(',', '.')
            accuracy = float(val)
        else:
            # Fallback: Procura PRECISÃO/PRECISAO seguido de número decimal
            match_acc_fb = re.search(
                r'(?:PRECIS[ÃA]O|Accuracy)\s*[\n:]?\s*(\d{1,3}[\.,]?\d?)',
                texto, re.IGNORECASE
            )
            if match_acc_fb:
                val = match_acc_fb.group(1).replace(',', '.')
                accuracy = float(val)
        
        # Fallback adicional: Procura ACERTOS no formato 119/120
        if score is None:
            match_acertos = re.search(r'(\d{1,3})\s*/\s*(\d{1,3})', texto)
            if match_acertos:
                acertos = int(match_acertos.group(1))
                total = int(match_acertos.group(2))
                score = acertos  # Usa acertos como score de backup
                if accuracy is None and total > 0:
                    accuracy = round((acertos / total) * 100, 1)
                
        return score, accuracy

if __name__ == "__main__":
    app = MetronomoDinamico()
    app.iniciar()
