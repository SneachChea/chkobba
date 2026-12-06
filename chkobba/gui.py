"""Interface Tkinter de la Chkobba : aucune règle de jeu ici."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .ai import LEVELS, make_ai
from .engine import DEALS_PER_ROUND, RANK_LABELS, TARGET_SCORE, Card, Game, Play

FELT = "#0b6b3a"
DARK = "#073d22"
DEEPER = "#052e1a"
CREAM = "#fdf6e3"
INK = "#1b1b1b"
RED = "#b22222"
GOLD = "#d4af37"
MUTED = "#cfe3d6"
FONT = "DejaVu Sans"


class CardView(tk.Canvas):
    WIDTH = 80
    HEIGHT = 112

    def __init__(
        self,
        parent: tk.Misc,
        card: Card | None = None,
        face_down: bool = False,
        command=None,
    ):
        super().__init__(
            parent,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=FELT,
            highlightthickness=0,
            bd=0,
            takefocus=1 if command is not None else 0,
        )
        self.card = card
        self.face_down = face_down
        self.command = command
        self._border = None
        self._focused = False
        self._hovered = False
        self._draw()
        if command is not None:
            self.configure(cursor="hand2")
            self.bind("<Button-1>", self._activate)
            self.bind("<Return>", self._activate)
            self.bind("<space>", self._activate)
            self.bind("<Enter>", self._enter)
            self.bind("<Leave>", self._leave)
            self.bind("<FocusIn>", self._focus_in)
            self.bind("<FocusOut>", self._focus_out)

    def _draw(self) -> None:
        self.delete("all")
        width, height = self.WIDTH, self.HEIGHT
        if self.face_down:
            self.create_rectangle(
                2, 2, width - 2, height - 2, fill="#7a1f1f", outline=GOLD, width=2
            )
            self.create_rectangle(
                8, 8, width - 8, height - 8, outline="#f3e3b3", width=1
            )
            self.create_text(
                width / 2,
                height / 2,
                text="✦",
                fill=GOLD,
                font=(FONT, 30),
            )
            return

        assert self.card is not None
        color = RED if self.card.suit in "♥♦" else INK
        special = self.card.is_seven_of_diamonds
        self._border = self.create_rectangle(
            2,
            2,
            width - 2,
            height - 2,
            fill=CREAM,
            outline=GOLD if special else "#2b2b2b",
            width=3 if special else 1,
        )
        rank = RANK_LABELS.get(self.card.rank, str(self.card.rank))
        self.create_text(
            9, 6, text=rank, anchor="nw", fill=color, font=(FONT, 17, "bold")
        )
        self.create_text(
            9, 28, text=self.card.suit, anchor="nw", fill=color, font=(FONT, 14, "bold")
        )
        self.create_text(
            width / 2 + 4,
            height / 2 + 6,
            text=self.card.suit,
            fill=color,
            font=(FONT, 32, "bold"),
        )
        self.create_text(
            width - 9, height - 6, text=rank, anchor="se", fill=color, font=(FONT, 12)
        )
        if special:
            self.create_text(width - 8, 6, text="★", anchor="ne", fill=GOLD)

    def _activate(self, _event=None) -> str:
        self.focus_set()
        if self.command is not None:
            self.command()
        return "break"

    def _enter(self, _event=None) -> None:
        self._hovered = True
        self._apply_border()

    def _leave(self, _event=None) -> None:
        self._hovered = False
        self._apply_border()

    def _focus_in(self, _event=None) -> None:
        self._focused = True
        self._apply_border()

    def _focus_out(self, _event=None) -> None:
        self._focused = False
        self._apply_border()

    def _apply_border(self) -> None:
        if self._border is None or self.card is None:
            return
        special = self.card.is_seven_of_diamonds
        if self._focused:
            outline, width = "#7fd4ff", 3
        elif self._hovered:
            outline, width = "#ffcf40", 3
        elif special:
            outline, width = GOLD, 3
        else:
            outline, width = "#2b2b2b", 1
        self.itemconfigure(self._border, outline=outline, width=width)


class ChkobbaGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chkobba — vous contre l'IA")
        self.geometry("1150x800")
        self.minsize(1000, 720)
        self.configure(bg=FELT)

        self.game = Game()
        self.level = "moyen"
        self.ai = make_ai(self.level)
        self._dialog: tk.Toplevel | None = None
        self._flash_job = None
        self._generation = 0
        self._announced_last_deal = False

        self._build_ui()
        self._log("Nouvelle partie.")
        self._announce_round()
        self.refresh()
        if self.game.turn == 1:
            self._schedule_ai()

    # Construction

    def _build_ui(self) -> None:
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, minsize=320)

        header = tk.Frame(self, bg=DARK)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            header,
            text="CHKOBBA",
            font=(FONT, 24, "bold"),
            fg=GOLD,
            bg=DARK,
        ).pack(side="left", padx=18, pady=8)
        tk.Label(
            header,
            text=f"Vous contre l'IA · premier à {TARGET_SCORE} points",
            font=(FONT, 12),
            fg=MUTED,
            bg=DARK,
        ).pack(side="left", padx=8)
        tk.Button(
            header,
            text="Nouvelle partie",
            command=self._new_game,
            bg=GOLD,
            fg=DARK,
            activebackground="#f0d060",
            relief="flat",
            padx=14,
            pady=5,
            font=(FONT, 11, "bold"),
            cursor="hand2",
        ).pack(side="right", padx=18)

        self.level_var = tk.StringVar(value=self.level.capitalize())
        self.level_box = ttk.Combobox(
            header,
            textvariable=self.level_var,
            values=tuple(name.capitalize() for name in LEVELS),
            state="readonly",
            width=9,
        )
        self.level_box.pack(side="right", padx=(0, 4), pady=8)
        self.level_box.bind("<<ComboboxSelected>>", self._level_changed)
        tk.Label(
            header,
            text="Niveau",
            font=(FONT, 11),
            fg=MUTED,
            bg=DARK,
        ).pack(side="right", padx=(8, 4))

        play = tk.Frame(self, bg=FELT)
        play.grid(row=1, column=0, sticky="nsew", padx=16, pady=8)

        ai_zone = tk.Frame(play, bg=FELT)
        ai_zone.pack(fill="x")
        tk.Label(
            ai_zone, text="IA", font=(FONT, 13, "bold"), fg=MUTED, bg=FELT
        ).pack()
        self.ai_hand_frame = tk.Frame(ai_zone, bg=FELT)
        self.ai_hand_frame.pack(pady=4)

        table_zone = tk.Frame(play, bg=FELT)
        table_zone.pack(fill="both", expand=True)
        self.final_var = tk.StringVar()
        tk.Label(
            table_zone,
            textvariable=self.final_var,
            font=(FONT, 14, "bold"),
            fg="#ffdd66",
            bg=FELT,
        ).pack()
        self.flash_var = tk.StringVar()
        tk.Label(
            table_zone,
            textvariable=self.flash_var,
            font=(FONT, 14, "bold"),
            fg=GOLD,
            bg=FELT,
        ).pack()
        self.table_holder = tk.Frame(table_zone, bg=FELT)
        self.table_holder.pack(expand=True)
        self.table_frame = tk.Frame(self.table_holder, bg=FELT)
        self.table_frame.pack()

        human_zone = tk.Frame(play, bg=FELT)
        human_zone.pack(fill="x")
        self.human_hand_frame = tk.Frame(human_zone, bg=FELT)
        self.human_hand_frame.pack(pady=4)
        tk.Label(
            human_zone,
            text="Votre main — cliquez sur une carte",
            font=(FONT, 12, "bold"),
            fg=MUTED,
            bg=FELT,
        ).pack()

        sidebar = tk.Frame(self, bg=DARK, width=340)
        sidebar.grid(row=1, column=1, sticky="nsew")
        sidebar.grid_propagate(False)
        self.human_score_var = tk.StringVar()
        self.ai_score_var = tk.StringVar()
        self.human_stats_var = tk.StringVar()
        self.ai_stats_var = tk.StringVar()
        self.round_var = tk.StringVar()
        self.deck_var = tk.StringVar()
        self.last_move_var = tk.StringVar(value="—")
        self._score_block(sidebar, "Vous", self.human_score_var, self.human_stats_var)
        self._score_block(sidebar, "IA", self.ai_score_var, self.ai_stats_var)
        tk.Label(
            sidebar,
            textvariable=self.round_var,
            font=(FONT, 11),
            fg=MUTED,
            bg=DARK,
        ).pack(anchor="w", padx=16, pady=(10, 0))
        tk.Label(
            sidebar,
            textvariable=self.deck_var,
            font=(FONT, 11),
            fg=MUTED,
            bg=DARK,
        ).pack(anchor="w", padx=16)
        tk.Label(
            sidebar, text="Dernier coup", font=(FONT, 12, "bold"), fg=GOLD, bg=DARK
        ).pack(anchor="w", padx=16, pady=(14, 2))
        tk.Label(
            sidebar,
            textvariable=self.last_move_var,
            font=(FONT, 10),
            fg=MUTED,
            bg=DARK,
            wraplength=280,
            justify="left",
        ).pack(anchor="w", padx=16)
        tk.Label(
            sidebar, text="Journal", font=(FONT, 12, "bold"), fg=GOLD, bg=DARK
        ).pack(anchor="w", padx=16, pady=(14, 2))
        self.log_text = tk.Text(
            sidebar,
            height=10,
            width=30,
            bg=DEEPER,
            fg="#d9eadf",
            insertbackground=MUTED,
            relief="flat",
            wrap="word",
            font=(FONT, 10),
            padx=8,
            pady=8,
        )
        self.log_text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.log_text.configure(state="disabled")

        self.status_var = tk.StringVar()
        tk.Label(
            self,
            textvariable=self.status_var,
            font=(FONT, 12, "bold"),
            fg=CREAM,
            bg=DARK,
            anchor="w",
            padx=18,
            pady=7,
        ).grid(row=2, column=0, columnspan=2, sticky="ew")

    def _level_changed(self, _event=None) -> None:
        self.level = self.level_var.get().lower()
        self.ai = make_ai(self.level)
        self._log(f"Niveau {self.level.capitalize()}.")

    def _score_block(
        self,
        parent: tk.Misc,
        title: str,
        score_var: tk.StringVar,
        stats_var: tk.StringVar,
    ) -> None:
        frame = tk.Frame(parent, bg=DARK)
        frame.pack(fill="x", padx=16, pady=(12, 0))
        head = tk.Frame(frame, bg=DARK)
        head.pack(fill="x")
        tk.Label(
            head,
            text=title,
            font=(FONT, 14, "bold"),
            fg=CREAM,
            bg=DARK,
        ).pack(side="left")
        tk.Label(
            head,
            textvariable=score_var,
            font=(FONT, 22, "bold"),
            fg=GOLD,
            bg=DARK,
        ).pack(side="right")
        tk.Label(
            frame,
            textvariable=stats_var,
            font=(FONT, 10),
            fg=MUTED,
            bg=DARK,
            justify="left",
        ).pack(anchor="w")

    # Mise à jour de l'affichage

    def refresh(self) -> None:
        self._refresh_hands()
        self._refresh_table()
        self._refresh_panels()
        self._refresh_status()

    @staticmethod
    def _clear(frame: tk.Misc) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _refresh_hands(self) -> None:
        self._clear(self.ai_hand_frame)
        for _ in self.game.hands[1]:
            CardView(self.ai_hand_frame, face_down=True).pack(side="left", padx=4)
        self._clear(self.human_hand_frame)
        self.human_views: list[CardView] = []
        for card in self.game.hands[0]:
            view = CardView(
                self.human_hand_frame,
                card=card,
                command=lambda current=card: self._human_play(current),
            )
            view.pack(side="left", padx=4)
            self.human_views.append(view)
        if (
            self.game.phase == "playing"
            and self.game.turn == 0
            and self.human_views
        ):
            self.human_views[0].focus_set()

    def _refresh_table(self) -> None:
        self._clear(self.table_frame)
        if not self.game.table:
            tk.Label(
                self.table_frame,
                text="— table vide —",
                font=(FONT, 12),
                fg=MUTED,
                bg=FELT,
            ).pack(pady=20)
            return
        for index, card in enumerate(self.game.table):
            CardView(self.table_frame, card=card).grid(
                row=index // 8, column=index % 8, padx=4, pady=4
            )

    def _stats_for(self, player: int) -> str:
        cards = self.game.captured[player]
        diamonds = sum(1 for card in cards if card.suit == "♦")
        sevens = sum(1 for card in cards if card.rank == 7)
        saba = "oui" if any(card.is_seven_of_diamonds for card in cards) else "non"
        return (
            f"Cartes {len(cards)} · Carreaux {diamonds} · 7 : {sevens} · 7♦ : {saba}\n"
            f"Chkobbas en cours : {self.game.chkobbas[player]}"
        )

    def _refresh_panels(self) -> None:
        self.human_score_var.set(str(self.game.scores[0]))
        self.ai_score_var.set(str(self.game.scores[1]))
        self.human_stats_var.set(self._stats_for(0))
        self.ai_stats_var.set(self._stats_for(1))
        self.round_var.set(
            f"Manche {self.game.round_number} · distribution "
            f"{self.game.deal_index}/{DEALS_PER_ROUND}"
        )
        self.deck_var.set(f"Pioche : {len(self.game.deck)} cartes")

    def _refresh_status(self) -> None:
        if self.game.phase == "playing":
            if self.game.turn == 0:
                self.status_var.set("À vous de jouer — cliquez sur une carte.")
            else:
                self.status_var.set("L'IA réfléchit…")
        elif self.game.phase == "round_over":
            self.status_var.set("Manche terminée.")
        else:
            self.status_var.set("Partie terminée.")

        on_last_deal = self.game.phase == "playing" and self.game.is_last_deal
        self.final_var.set("DERNIER TOUR — PAS DE CHKOBBA" if on_last_deal else "")
        if on_last_deal and not self._announced_last_deal:
            self._announced_last_deal = True
            self._log("Dernier tour : aucune chkobba au dernier pli.")

    # Actions de jeu

    def _human_play(self, card: Card) -> None:
        if self.game.phase != "playing" or self.game.turn != 0:
            return
        options = self.game.legal_captures(card)
        if not options:
            capture: tuple[Card, ...] = ()
        elif len(options) == 1:
            capture = options[0]
        else:
            chosen = self._ask_capture(card, options)
            if chosen is None:
                return
            capture = chosen
        self._apply_play(0, card, capture)

    def _ask_capture(
        self, card: Card, options: list[tuple[Card, ...]]
    ) -> tuple[Card, ...] | None:
        dialog = tk.Toplevel(self)
        dialog.title("Choisir une prise")
        dialog.configure(bg=FELT)
        dialog.transient(self)
        dialog.resizable(False, False)
        tk.Label(
            dialog,
            text=f"Vous jouez {card}. Quelle prise ?",
            font=(FONT, 13, "bold"),
            fg=CREAM,
            bg=FELT,
        ).pack(padx=18, pady=(14, 8))
        chosen: dict[str, tuple[Card, ...] | None] = {"value": None}

        def pick(capture: tuple[Card, ...]) -> None:
            chosen["value"] = capture
            dialog.destroy()

        first_option = None
        for capture in options:
            option = tk.Button(
                dialog,
                text=" + ".join(str(taken) for taken in capture),
                command=lambda current=capture: pick(current),
                bg=CREAM,
                fg=INK,
                activebackground=GOLD,
                relief="flat",
                padx=12,
                pady=4,
                font=(FONT, 11),
                cursor="hand2",
            )
            option.pack(fill="x", padx=18, pady=3)
            if first_option is None:
                first_option = option
        tk.Button(
            dialog,
            text="Annuler",
            command=dialog.destroy,
            bg=DARK,
            fg=MUTED,
            activebackground=FELT,
            relief="flat",
            padx=12,
            pady=3,
            font=(FONT, 10),
            cursor="hand2",
        ).pack(padx=18, pady=(6, 14))
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        self._center_dialog(dialog)
        dialog.grab_set()
        (first_option or dialog).focus_set()
        self.wait_window(dialog)
        return chosen["value"]

    def _apply_play(
        self, player: int, card: Card, capture: tuple[Card, ...]
    ) -> None:
        table_before = len(self.game.table)
        play = self.game.play(player, card, capture)
        message = self._describe_play(play, table_before)
        self._log(message)
        self.last_move_var.set(message)
        self.refresh()
        if play.chkobba:
            self._flash("Chkobba ! +1 point")
        if self.game.phase == "playing":
            if self.game.turn == 1:
                self._schedule_ai()
        else:
            generation = self._generation
            self.after(300, lambda: self._show_result(generation))

    def _describe_play(self, play: Play, table_before: int) -> str:
        name = "Vous" if play.player == 0 else "IA"
        if play.captured:
            taken = ", ".join(str(card) for card in play.captured)
            message = f"{name} joue {play.card} et prend {taken}."
        else:
            message = f"{name} joue {play.card}."
        if play.leftovers_to is not None:
            count = table_before + (0 if play.captured else 1) - len(play.captured)
            owner = "vous" if play.leftovers_to == 0 else "l'IA"
            message += f" Fin de manche : {count} carte(s) pour {owner}."
        if play.chkobba:
            message += " Chkobba ! +1 point."
        return message

    def _schedule_ai(self) -> None:
        generation = self._generation
        self.after(600, lambda: self._ai_turn(generation))

    def _ai_turn(self, generation: int) -> None:
        if generation != self._generation:
            return
        if self.game.phase != "playing" or self.game.turn != 1:
            return
        card, capture = self.ai.choose(self.game, 1)
        self._apply_play(1, card, capture)

    # Journal, annonces, dialogues

    def _log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _flash(self, message: str) -> None:
        self.flash_var.set(message)
        if self._flash_job is not None:
            self.after_cancel(self._flash_job)
        self._flash_job = self.after(1800, lambda: self.flash_var.set(""))

    def _announce_round(self) -> None:
        starter = "vous commencez" if self.game.starter == 0 else "l'IA commence"
        dealer = "l'IA donne" if self.game.dealer == 1 else "vous donnez"
        self._log(f"Manche {self.game.round_number} — {starter} ; {dealer}.")

    def _close_dialog(self) -> None:
        if self._dialog is None:
            return
        try:
            self._dialog.grab_release()
        except tk.TclError:
            pass
        self._dialog.destroy()
        self._dialog = None

    def _center_dialog(self, dialog: tk.Toplevel) -> None:
        dialog.update_idletasks()
        width = dialog.winfo_reqwidth()
        height = dialog.winfo_reqheight()
        x = self.winfo_rootx() + (self.winfo_width() - width) // 2
        y = self.winfo_rooty() + (self.winfo_height() - height) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _show_result(self, generation: int) -> None:
        if generation != self._generation:
            return
        if self._dialog is not None or self.game.phase == "playing":
            return
        result = self.game.round_result
        if result is None:
            return

        names = ("Vous", "IA")

        def pair(values: list[int] | tuple[int, int]) -> str:
            return f"{names[0]} {values[0]} — {names[1]} {values[1]}"

        def winner_of(category: str) -> str:
            winner = result.final_points[category]
            return names[winner] if winner is not None else "personne"

        cards = [len(pile) for pile in self.game.captured]
        diamonds = [
            sum(1 for card in pile if card.suit == "♦")
            for pile in self.game.captured
        ]
        sevens = [
            sum(1 for card in pile if card.rank == 7) for pile in self.game.captured
        ]
        sixes = [
            sum(1 for card in pile if card.rank == 6) for pile in self.game.captured
        ]
        lines = [
            f"Cartes : {pair(cards)}  →  {winner_of('carta')}",
            f"Carreaux : {pair(diamonds)}  →  {winner_of('dinari')}",
            f"7 : {pair(sevens)} · 6 : {pair(sixes)}  →  {winner_of('barmila')}",
            f"7♦ : {winner_of('saba')}",
            f"Chkobbas : {pair(result.chkobba_counts)}",
            "",
            f"Points de la manche : {pair(result.points)}",
            f"Total : {pair(result.totals)}",
        ]
        if result.game_over:
            if result.winner == 0:
                lines.append("\nVous gagnez la partie !")
            elif result.winner == 1:
                lines.append("\nL'IA gagne la partie.")
            else:
                lines.append("\nÉgalité : une manche supplémentaire.")

        title = "Partie terminée" if result.game_over else (
            f"Manche {self.game.round_number} terminée"
        )
        dialog = tk.Toplevel(self)
        self._dialog = dialog
        dialog.title(title)
        dialog.configure(bg=DARK)
        dialog.transient(self)
        dialog.resizable(False, False)
        tk.Label(
            dialog,
            text=title,
            font=(FONT, 18, "bold"),
            fg=GOLD,
            bg=DARK,
        ).pack(padx=26, pady=(18, 8))
        for line in lines:
            tk.Label(
                dialog,
                text=line,
                font=(FONT, 11),
                fg=CREAM,
                bg=DARK,
                anchor="w",
                justify="left",
            ).pack(fill="x", padx=26, pady=1)
        action = self._new_game if result.game_over else self._next_round
        action_button = tk.Button(
            dialog,
            text="Nouvelle partie" if result.game_over else "Manche suivante",
            command=action,
            bg=GOLD,
            fg=DARK,
            activebackground="#f0d060",
            relief="flat",
            padx=16,
            pady=5,
            font=(FONT, 11, "bold"),
            cursor="hand2",
        )
        action_button.pack(pady=16)
        dialog.protocol("WM_DELETE_WINDOW", action)
        dialog.bind("<Escape>", lambda _event: action())
        self._center_dialog(dialog)
        dialog.grab_set()
        action_button.focus_set()

    def _next_round(self) -> None:
        self._close_dialog()
        self.game.new_round()
        self._announced_last_deal = False
        self.flash_var.set("")
        self._announce_round()
        self.refresh()
        if self.game.turn == 1:
            self._schedule_ai()

    def _new_game(self) -> None:
        self._close_dialog()
        self._generation += 1
        self.game = Game()
        self.ai = make_ai(self.level)
        self._announced_last_deal = False
        self.flash_var.set("")
        self.last_move_var.set("—")
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self._log("Nouvelle partie.")
        self._announce_round()
        self.refresh()
        if self.game.turn == 1:
            self._schedule_ai()


def main() -> None:
    app = ChkobbaGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
