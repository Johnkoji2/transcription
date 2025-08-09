
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import speech_recognition as sr
import os
import sys
import json

# =========================
# 🎛️ CONFIGURATION GLOBALE
# =========================
CONFIG = {
    "WINDOW_MIN_SIZE": (640, 480),
    "FONT_TITLE": ("Helvetica", 18, "bold"),
    "FONT_TEXT": ("Helvetica", 14),
    "DEFAULT_LANG": "fr-FR",        # code langue par défaut
    "DEFAULT_ENGINE": "google",     # "google" ou "sphinx"
    "SAVE_ON_STOP": False,          # si True, enregistre automatiquement à l'arrêt
    "AUTO_ADJUST_FOR_AMBIENT": True # ajustement du bruit ambiant au démarrage
}

# Liste de langues communes (affiche nom lisible : code)
LANGUAGES = {
    "Français (France)": "fr-FR",
    "English (US)": "en-US",
    "English (UK)": "en-GB",
    "Español (España)": "es-ES",
    "Deutsch (Deutschland)": "de-DE",
    "Português (Brasil)": "pt-BR",
    "Italiano (Italia)": "it-IT",
    "Nederlands (NL)": "nl-NL",
    "العربية (العالم)": "ar-SA",
    "中文 (普通话)": "zh-CN",
    "日本語": "ja-JP",
    # ajoute d'autres si besoin
}

ENGINES = ["google", "sphinx"]  # sphinx optionnel (offline)


class MultiLangTranscriber:
    def __init__(self, root):
        self.root = root
        self.root.title("🌍 Transcripteur Multilangue")
        self.root.minsize(*CONFIG["WINDOW_MIN_SIZE"])
        self.root.configure(bg="#1e272e")

        # layout responsive
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        # Styles simples
        style = ttk.Style()
        style.theme_use("clam")

        # Title
        lbl = tk.Label(root, text="Transcripteur Multilangue", font=CONFIG["FONT_TITLE"],
                       bg="#1e272e", fg="#00cec9")
        lbl.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        # Top controls frame
        top_frame = tk.Frame(root, bg="#1e272e")
        top_frame.grid(row=1, column=0, sticky="ew", padx=10)
        top_frame.columnconfigure(1, weight=1)
        top_frame.columnconfigure(3, weight=1)

        # Micro selector
        tk.Label(top_frame, text="🎤 Micro :", bg="#1e272e", fg="#ecf0f1").grid(row=0, column=0, sticky="w")
        self.mic_combobox = ttk.Combobox(top_frame, state="readonly")
        self.mic_combobox.grid(row=0, column=1, sticky="ew", padx=5)

        # Language selector
        tk.Label(top_frame, text="🌐 Langue :", bg="#1e272e", fg="#ecf0f1").grid(row=0, column=2, sticky="w")
        self.lang_combobox = ttk.Combobox(top_frame, state="readonly")
        self.lang_combobox.grid(row=0, column=3, sticky="ew", padx=5)

        # Engine selector
        tk.Label(top_frame, text="⚙️ Moteur :", bg="#1e272e", fg="#ecf0f1").grid(row=0, column=4, sticky="w", padx=(10,0))
        self.engine_combobox = ttk.Combobox(top_frame, state="readonly", width=10, values=ENGINES)
        self.engine_combobox.grid(row=0, column=5, sticky="e", padx=5)

        # Fill mic & languages
        self.recognizer = sr.Recognizer()
        self.microphone_list = sr.Microphone.list_microphone_names()
        mic_values = [f"{i} - {name}" for i, name in enumerate(self.microphone_list)]
        self.mic_combobox["values"] = mic_values
        if mic_values:
            self.mic_combobox.current(0)

        lang_vals = list(LANGUAGES.keys())
        self.lang_combobox["values"] = lang_vals
        # select default language by code if present, else first
        default_lang_name = next((k for k, v in LANGUAGES.items() if v == CONFIG["DEFAULT_LANG"]), None)
        if default_lang_name and default_lang_name in lang_vals:
            self.lang_combobox.set(default_lang_name)
        else:
            if lang_vals:
                self.lang_combobox.current(0)

        # engine
        if CONFIG["DEFAULT_ENGINE"] in ENGINES:
            self.engine_combobox.set(CONFIG["DEFAULT_ENGINE"])
        else:
            self.engine_combobox.current(0)

        # Text area
        self.text_area = scrolledtext.ScrolledText(root, wrap=tk.WORD,
                                                   font=CONFIG["FONT_TEXT"], bg="#dfe6e9")
        self.text_area.grid(row=2, column=0, padx=10, pady=10, sticky="nsew")

        # Buttons
        btn_frame = tk.Frame(root, bg="#1e272e")
        btn_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=(0,10))
        btn_frame.columnconfigure((0,1,2), weight=1)

        self.start_btn = tk.Button(btn_frame, text="▶️ Démarrer", bg="#00b894", fg="white",
                                   command=self.start, relief="flat")
        self.start_btn.grid(row=0, column=0, padx=5, sticky="ew")

        self.stop_btn = tk.Button(btn_frame, text="⏹️ Arrêter", bg="#d63031", fg="white",
                                  command=self.stop, relief="flat")
        self.stop_btn.grid(row=0, column=1, padx=5, sticky="ew")

        self.save_btn = tk.Button(btn_frame, text="💾 Sauvegarder", bg="#0984e3", fg="white",
                                  command=self.save, relief="flat")
        self.save_btn.grid(row=0, column=2, padx=5, sticky="ew")

        # Status
        self.status_lbl = tk.Label(root, text="⏹️ Prêt", bg="#1e272e", fg="#ecf0f1")
        self.status_lbl.grid(row=4, column=0, sticky="ew", padx=10, pady=(0,10))

        # internal
        self.stop_listening = None  # stopper pour listen_in_background
        self.listening = False
        self.current_microphone_index = None

    def _get_selected_language_code(self):
        name = self.lang_combobox.get()
        return LANGUAGES.get(name, CONFIG["DEFAULT_LANG"])

    def _get_selected_engine(self):
        return self.engine_combobox.get()

    def start(self):
        if self.listening:
            return

        # determine device index
        mic_val = self.mic_combobox.get()
        if not mic_val:
            messagebox.showwarning("Avertissement", "Aucun microphone sélectionné.")
            return
        device_index = int(mic_val.split(" - ")[0])
        self.current_microphone_index = device_index

        language = self._get_selected_language_code()
        engine = self._get_selected_engine()

        # optionally adjust for ambient noise once
        try:
            mic = sr.Microphone(device_index=device_index)
        except Exception as e:
            messagebox.showerror("Erreur Micro", f"Impossible d'accéder au micro :\n{e}")
            return

        def callback(recognizer, audio):
            # runs in background thread
            try:
                if engine == "google":
                    text = recognizer.recognize_google(audio, language=language)
                elif engine == "sphinx":
                    # pocketsphinx must be installed and might not accept all language codes
                    text = recognizer.recognize_sphinx(audio, language=language)
                else:
                    text = recognizer.recognize_google(audio, language=language)

                if text:
                    # insert in UI thread
                    self.text_area.after(0, lambda: self._append_text(text))
            except sr.UnknownValueError:
                # silence / not understood
                pass
            except sr.RequestError as e:
                # API unreachable or other error
                self.text_area.after(0, lambda: messagebox.showerror("Erreur Reconnaissance", str(e)))

        # adjust for ambient noise (optional)
        try:
            with mic as source:
                if CONFIG["AUTO_ADJUST_FOR_AMBIENT"]:
                    self.status_lbl.config(text="🔊 Ajustement bruit ambiant...", fg="#f39c12")
                    self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
        except Exception as e:
            messagebox.showwarning("Attention", f"Impossible d'ajuster le bruit ambiant :\n{e}")

        # start background listening
        try:
            self.stop_listening = self.recognizer.listen_in_background(mic, callback, phrase_time_limit=None)
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible de démarrer l'écoute :\n{e}")
            return

        self.listening = True
        mic_name = self.microphone_list[device_index] if device_index < len(self.microphone_list) else str(device_index)
        self.status_lbl.config(text=f"🎙️ En écoute ({mic_name}) — {self._get_selected_language_code()}", fg="#00cec9")

    def stop(self):
        if not self.listening:
            return
        if self.stop_listening is not None:
            try:
                self.stop_listening(wait_for_stop=False)  # stop background listener
            except Exception:
                # fallback: call without args
                try:
                    self.stop_listening()
                except Exception:
                    pass
            self.stop_listening = None

        self.listening = False
        self.status_lbl.config(text="⏹️ Arrêté", fg="#ecf0f1")

        if CONFIG["SAVE_ON_STOP"]:
            self.save(auto=True)

    def save(self, auto=False):
        contenu = self.text_area.get("1.0", tk.END).strip()
        if not contenu:
            if not auto:
                messagebox.showwarning("Avertissement", "Aucun texte à enregistrer.")
            return
        if auto:
            # auto choose a filename
            filename = os.path.join(os.getcwd(), "transcription_auto.txt")
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(contenu)
                # no popup for auto save
            except Exception as e:
                messagebox.showerror("Erreur Sauvegarde", str(e))
            return

        file_path = filedialog.asksaveasfilename(defaultextension=".txt",
                                                 filetypes=[("Fichiers texte", "*.txt")],
                                                 title="Enregistrer la transcription")
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(contenu)
                messagebox.showinfo("Succès", f"Transcription enregistrée :\n{file_path}")
            except Exception as e:
                messagebox.showerror("Erreur Sauvegarde", str(e))

    def _append_text(self, text):
        self.text_area.insert(tk.END, text + "\n")
        self.text_area.see(tk.END)


if __name__ == "__main__":
    root = tk.Tk()
    app = MultiLangTranscriber(root)
    root.mainloop()
