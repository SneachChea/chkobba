"""Interface Tkinter de la Chkobba : aucune règle de jeu ici."""
from __future__ import annotations

import tkinter as tk
from math import cos, radians, sin
from pathlib import Path
from tkinter import ttk

from .ai import LEVELS, make_ai
from .engine import DEALS_PER_ROUND, RANK_LABELS, TARGET_SCORE, Card, Game, Play

FELT = "#154b3c"
DARK = "#102f28"
DEEPER = "#0c241f"
CREAM = "#fdf6e3"
INK = "#1b1b1b"
RED = "#b22222"
GOLD = "#e3bd70"
MUTED = "#cfe3d6"
RAIL = "#806848"
SLOT = "#739384"
FONT = "DejaVu Sans"


class CardView(tk.Canvas):
    WIDTH = 80
    HEIGHT = 112

    def __init__(
        self,
        parent: tk.Misc,
        card: Card | None = None,
        back: tk.PhotoImage | None = None,
        command=None,
        *,
        compact: bool = False,
    ):
        self.width, self.height = (58, 82) if compact else (self.WIDTH, self.HEIGHT)
        super().__init__(
            parent,
            width=self.width,
            height=self.height,
            bg=FELT,
            highlightthickness=0,
            bd=0,
            takefocus=1 if command is not None else 0,
        )
        self.card = card
        self.back = back
        self.command = command
        self.compact = compact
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
        width, height = self.width, self.height
        self.create_rectangle(6, 6, width - 1, height - 1, fill=DARK, outline="")
        if self.back is not None:
            self.create_image(width / 2, height / 2, image=self.back)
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
            tags="card-face",
        )
        rank = RANK_LABELS.get(self.card.rank, str(self.card.rank))
        self.create_text(
            9, 6, text=rank, anchor="nw", fill=color,
            font=(FONT, 13 if self.compact else 17, "bold"),
        )
        self.create_text(
            9, 23 if self.compact else 28, text=self.card.suit, anchor="nw", fill=color,
            font=(FONT, 11 if self.compact else 14, "bold"),
        )
        self.create_text(
            width / 2 + 4,
            height / 2 + 6,
            text=self.card.suit,
            fill=color,
            font=(FONT, 24 if self.compact else 32, "bold"),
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

    def set_compact(self, compact: bool) -> None:
        if self.compact == compact:
            return
        self.compact = compact
        self.width, self.height = (58, 82) if compact else (self.WIDTH, self.HEIGHT)
        self.configure(width=self.width, height=self.height)
        self._draw()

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
    FLIGHT_FRAMES = 18  # ~290 ms de vol vers la table, une image toutes les 16 ms
    PILE_FRAMES = 15  # ~240 ms d'envol vers le pli du preneur
    FRAME_MS = 16
    READ_MS = 650  # lecture de la prise avant l'envol
    LAND_MS = 300  # défausse : pause à l'arrivée avant d'appliquer
    STACK_X = 16  # base du tas de dos dans le canevas du pli (voir _draw_stack)
    STACK_Y = 7

    def __init__(self):
        super().__init__()
        self.title("Chkobba — vous contre l'IA")
        self.geometry("1160x800")
        self.minsize(1080, 740)
        self.configure(bg=DEEPER)

        source = tk.PhotoImage(
            master=self, file=str(Path(__file__).with_name("dos-carte-v2.png"))
        )
        self.card_back = source.subsample(19)
        self.stack_back = self.card_back.subsample(2)

        self.game = Game()
        self.level = "moyen"
        self.ai = make_ai(self.level)
        self._dialog: tk.Toplevel | None = None
        self._flash_job: str | None = None
        self._anim_job: str | None = None
        self._flight: CardView | None = None
        self._floats: list[CardView] = []
        self.table_views: list[CardView] = []
        self.ai_views: list[CardView] = []
        self.human_views: list[CardView] = []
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

        play = tk.Frame(
            self, bg=FELT, highlightthickness=2, highlightbackground=RAIL, pady=8
        )
        play.grid(row=1, column=0, sticky="nsew", padx=16, pady=12)
        play.grid_columnconfigure(0, weight=1)
        play.grid_rowconfigure(1, weight=1)

        self.pile_views = []
        self.pile_vars = []
        self.human_hand_frame = self._build_seat(play, 2, "VOTRE MAIN", "Votre pli")
        self.ai_hand_frame = self._build_seat(play, 0, "MAIN DE L’IA", "Pli de l’IA")

        table_zone = tk.Frame(play, bg=FELT)
        table_zone.grid(row=1, column=0, sticky="nsew", padx=8)
        tk.Label(
            table_zone, text="◆  TABLE DE JEU  ◆", font=(FONT, 11, "bold"),
            fg=GOLD, bg=FELT,
        ).pack()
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
        table_holder = tk.Frame(table_zone, bg=FELT)
        table_holder.pack(fill="both", expand=True)
        deck = tk.Frame(table_holder, bg=FELT)
        deck.pack(side="left")
        self.deck_view = tk.Canvas(
            deck, width=60, height=68, bg=FELT, highlightthickness=0
        )
        self.deck_view.pack()
        self.deck_var = tk.StringVar()
        tk.Label(
            deck, textvariable=self.deck_var, font=(FONT, 10, "bold"),
            fg=MUTED, bg=FELT,
        ).pack()
        # Équilibre la mise en page à droite de la table ; aucune carte n'y
        # atterrit depuis l'animateur unifié.
        self.table_spacer = tk.Frame(table_holder, width=64, height=82, bg=FELT)
        self.table_spacer.pack(side="right")
        self.table_frame = tk.Frame(table_holder, bg=FELT)
        self.table_frame.pack(expand=True)

        sidebar = tk.Frame(self, bg=DARK, width=340)
        sidebar.grid(row=1, column=1, sticky="nsew")
        sidebar.grid_propagate(False)
        self.human_score_var = tk.StringVar()
        self.ai_score_var = tk.StringVar()
        self.human_stats_var = tk.StringVar()
        self.ai_stats_var = tk.StringVar()
        self.round_var = tk.StringVar()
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

    def _build_seat(
        self, parent: tk.Frame, row: int, title: str, pile_title: str
    ) -> tk.Frame:
        seat = tk.Frame(parent, bg=FELT)
        seat.grid(row=row, column=0, sticky="ew", padx=12)
        seat.grid_columnconfigure(1, weight=1)
        seat.grid_columnconfigure(0, minsize=182)
        hand = tk.Frame(seat, bg=FELT)
        hand.grid(row=0, column=1, sticky="n")
        tk.Label(
            hand, text=title, font=(FONT, 11, "bold"), fg=GOLD, bg=FELT
        ).pack(pady=(0, 4))
        cards = tk.Frame(hand, bg=FELT, height=CardView.HEIGHT)
        cards.pack()

        pile = tk.Frame(seat, bg=FELT)
        pile.grid(row=0, column=2, sticky="n")
        summary = tk.StringVar()
        tk.Label(
            pile, text=f"◆ {pile_title}", font=(FONT, 11, "bold"), fg=GOLD, bg=FELT
        ).pack()
        view = tk.Canvas(pile, width=182, height=115, bg=FELT, highlightthickness=0)
        view.pack()
        tk.Label(
            pile, textvariable=summary, font=(FONT, 10), fg=MUTED, bg=FELT
        ).pack()
        self.pile_views.append(view)
        self.pile_vars.append(summary)
        return cards

    def _score_block(
        self,
        parent: tk.Misc,
        title: str,
        score_var: tk.StringVar,
        stats_var: tk.StringVar,
    ) -> None:
        frame = tk.Frame(parent, bg=DEEPER, padx=10, pady=6)
        frame.pack(fill="x", padx=16, pady=(12, 0))
        head = tk.Frame(frame, bg=DEEPER)
        head.pack(fill="x")
        tk.Label(
            head,
            text=title,
            font=(FONT, 14, "bold"),
            fg=CREAM,
            bg=DEEPER,
        ).pack(side="left")
        tk.Label(
            head,
            textvariable=score_var,
            font=(FONT, 22, "bold"),
            fg=GOLD,
            bg=DEEPER,
        ).pack(side="right")
        tk.Label(
            frame,
            textvariable=stats_var,
            font=(FONT, 10),
            fg=MUTED,
            bg=DEEPER,
            justify="left",
        ).pack(anchor="w")

    # Mise à jour de l'affichage

    def refresh(self) -> None:
        self._refresh_hands()
        self._refresh_table()
        self._refresh_stacks()
        self._refresh_panels()
        self._refresh_status()

    @staticmethod
    def _clear(frame: tk.Misc) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _refresh_hands(self) -> None:
        self._sync_ai_hand()
        self._sync_human_hand()
        if (
            self.game.phase == "playing"
            and self.game.turn == 0
            and self.human_views
        ):
            self.human_views[0].focus_set()

    def _sync_ai_hand(self) -> None:
        remaining = self.ai_views[:]
        for view in [view for view in remaining if not view.find_all()]:
            # La vue vidée par l'animation est la carte jouée : elle quitte la main.
            remaining.remove(view)
            view.destroy()
        while len(remaining) > len(self.game.hands[1]):
            remaining.pop().destroy()
        while len(remaining) < len(self.game.hands[1]):
            view = CardView(self.ai_hand_frame, back=self.card_back)
            view.pack(side="left", padx=4)
            remaining.append(view)
        self.ai_views = remaining

    def _sync_human_hand(self) -> None:
        remaining = self.human_views[:]
        kept: list[CardView] = []
        for card in self.game.hands[0]:
            view = next((view for view in remaining if view.card == card), None)
            if view is None:
                view = self._new_human_view(card)
            else:
                remaining.remove(view)
            kept.append(view)
        for view in remaining:
            view.destroy()
        self.human_views = kept
        if [view.card for view in kept] != self.game.hands[0]:
            # Ordre inattendu (nouvelle main) : reconstruire dans l'ordre du modèle.
            for view in kept:
                view.destroy()
            self.human_views = [self._new_human_view(card) for card in self.game.hands[0]]

    def _new_human_view(self, card: Card) -> CardView:
        view = CardView(
            self.human_hand_frame,
            card=card,
            command=lambda current=card: self._human_play(current),
        )
        view.pack(side="left", padx=4)
        return view

    def _refresh_table(self, incoming: Card | None = None) -> CardView | None:
        if self.game.phase == "cut":
            self._clear(self.table_frame)
            self.table_views = []
            self._show_cut()
            return None
        self._drop_table_chrome()
        cards = self.game.table
        if incoming is not None:
            cards = [*cards, incoming]
        remaining = self.table_views[:]
        kept: list[CardView] = []
        for card in cards:
            view = next((view for view in remaining if view.card == card), None)
            if view is None:
                view = CardView(self.table_frame, card=card)
            else:
                remaining.remove(view)
            kept.append(view)
        for view in remaining:
            view.destroy()
        self.table_views = kept
        if not cards:
            tk.Label(
                self.table_frame,
                text="— table vide —",
                font=(FONT, 12),
                fg=MUTED,
                bg=FELT,
            ).pack(pady=20)
            return None
        columns = 7
        compact = len(cards) >= columns
        for index, view in enumerate(self.table_views):
            view.set_compact(compact)
            if not view.find_all():
                view._draw()
            view.grid(row=index // columns, column=index % columns, padx=3, pady=3)
        if incoming is not None:
            # Réserver la case de la défausse sans encore modifier la partie.
            slot = self.table_views[-1]
            slot.delete("all")
            return slot
        return None

    def _drop_table_chrome(self) -> None:
        known = set(self.table_views)
        for child in self.table_frame.winfo_children():
            if child not in known:
                child.destroy()

    def _show_cut(self) -> None:
        card = self.game.cut_card
        assert card is not None
        human = self.game.starter == 0
        tk.Label(
            self.table_frame,
            text="Votre carte de coupe" if human else "L’IA regarde sa carte de coupe…",
            font=(FONT, 12, "bold"), fg=CREAM, bg=FELT,
        ).pack(pady=(0, 6))
        CardView(
            self.table_frame, card=card if human else None,
            back=None if human else self.card_back,
        ).pack()
        if human:
            options = tk.Frame(self.table_frame, bg=FELT)
            options.pack(pady=(8, 0))
            for keep, label in ((True, "Garder"), (False, "Poser sur la table")):
                button = tk.Button(
                    options, text=label, command=lambda keep=keep: self._resolve_cut(keep),
                    bg=GOLD if keep else CREAM, fg=DARK, activebackground=GOLD,
                    relief="flat", padx=12, pady=4, font=(FONT, 11, "bold"),
                    cursor="hand2",
                )
                button.pack(side="left", padx=4)
                if keep:
                    button.focus_set()

    def _draw_stack(self, view: tk.Canvas, count: int, x: int, y: int) -> None:
        view.delete("all")
        if not count:
            view.create_rectangle(
                x, y, x + self.stack_back.width(), y + self.stack_back.height(),
                outline=SLOT, dash=(3, 3),
            )
        for offset in range(min(count, 3) - 1, -1, -1):
            view.create_image(
                x + 3 * offset, y + 3 * offset, image=self.stack_back,
                anchor="nw", tags="card-back",
            )

    def _refresh_stacks(self) -> None:
        deck_count = len(self.game.deck)
        self._draw_stack(self.deck_view, deck_count, 9, 3)
        self.deck_var.set(f"Pioche · {deck_count}")
        for player, view in enumerate(self.pile_views):
            count = len(self.game.captured[player])
            markers = self.game.chkobba_cards[player]
            self.pile_vars[player].set(f"Cartes : {count} · Chkobbas : {len(markers)}")
            self._draw_stack(view, count, self.STACK_X, self.STACK_Y)
            for index, card in enumerate(markers):
                self._draw_chkobba(view, card, index)

    @staticmethod
    def _draw_chkobba(view: tk.Canvas, card: Card, index: int) -> None:
        x = 32 + (index % 5) * 29
        y = 30 + (index // 5) * 20
        angle = 9 if index % 2 == 0 else -7
        cosine, sine = cos(radians(angle)), sin(radians(angle))

        def point(dx: int, dy: int) -> tuple[float, float]:
            return x + dx * cosine + dy * sine, y - dx * sine + dy * cosine

        corners = (
            (-25, -16), (25, -16), (28, -13), (28, 13),
            (25, 16), (-25, 16), (-28, 13), (-28, -13),
        )
        face = [point(dx, dy) for dx, dy in corners]
        view.create_polygon([(px + 1, py + 2) for px, py in face], fill=DARK)
        view.create_polygon(face, fill=CREAM, outline=RAIL, tags="chkobba-card")
        color = RED if card.suit in "♥♦" else INK
        rank = RANK_LABELS.get(card.rank, str(card.rank))
        view.create_text(
            *point(-20, -6), text=rank,
            angle=angle, fill=color, font=(FONT, 9, "bold"), tags="chkobba-label",
        )
        view.create_text(
            *point(-8, -6), text=card.suit, angle=angle, fill=color,
            font=(FONT, 12), tags="chkobba-suit",
        )
        view.create_text(
            *point(20, 7), text=rank, angle=angle + 180, fill=color, font=(FONT, 8),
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
        stage = (
            "Coupe" if self.game.phase == "cut"
            else f"distribution {self.game.deal_index}/{DEALS_PER_ROUND}"
        )
        self.round_var.set(f"Manche {self.game.round_number} · {stage}")

    def _refresh_status(self) -> None:
        if self.game.phase == "cut":
            self.status_var.set(
                "À vous de garder la carte ou de la poser sur la table."
                if self.game.starter == 0 else "L’IA choisit avant la distribution…"
            )
        elif self.game.phase == "playing":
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

    def _resolve_cut(self, keep: bool) -> None:
        card = self.game.cut_card
        if card is None or self.game.phase != "cut":
            return
        dealt = self.game.choose_cut(keep)
        if not dealt:
            message = "Donne à refaire : trois cartes de même valeur."
        elif self.game.starter == 0:
            message = f"Coupe : vous {'gardez' if keep else 'posez'} {card}."
        else:
            message = "Coupe : l’IA garde la carte." if keep else f"Coupe : l’IA pose {card}."
        self._log(message)
        self.refresh()
        if dealt:
            self._clear_flash()
        else:
            self._flash(message)
        if self.game.turn == 1:
            self._schedule_ai()

    def _human_play(self, card: Card) -> None:
        if self.game.phase != "playing" or self.game.turn != 0:
            return
        if self._flight is not None:
            return  # un coup est déjà en vol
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
        self._animate_play(0, card, capture)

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
        if self._anim_job is not None:
            # Annule le _ai_turn en attente : écraser son id le laisserait fuir.
            self.after_cancel(self._anim_job)
        self._anim_job = self.after(120, self._ai_turn, self._generation)

    def _ai_turn(self, generation: int) -> None:
        if generation != self._generation or self.game.turn != 1:
            return
        if self.game.phase == "cut":
            card = self.game.cut_card
            assert card is not None
            self._resolve_cut(self.ai.keep_cut(card))
            return
        if self.game.phase != "playing" or self._flight is not None:
            return
        card, capture = self.ai.choose(self.game, 1)
        self._animate_play(1, card, capture)

    def _center_of(self, widget: tk.Widget) -> tuple[float, float]:
        return (
            widget.winfo_rootx() - self.winfo_rootx() + widget.winfo_width() / 2,
            widget.winfo_rooty() - self.winfo_rooty() + widget.winfo_height() / 2,
        )

    def _animate_play(
        self, player: int, card: Card, capture: tuple[Card, ...]
    ) -> None:
        """Vol de la carte jouée jusqu'à sa prise (ou sa case) avant d'appliquer le coup."""
        if player == 1:
            source = self.ai_hand_frame.winfo_children()[self.game.hands[1].index(card)]
        else:
            source = next(
                view for view in self.human_hand_frame.winfo_children()
                if isinstance(view, CardView) and view.card == card
            )
        start_x, start_y = self._center_of(source)
        source.delete("all")

        slot = None
        if capture:
            # La prise se lit pendant le vol : proies surlignées, carte posée dessus.
            for view in self.table_frame.winfo_children():
                if isinstance(view, CardView) and view.card in capture:
                    view.addtag_withtag("captured", "card-face")
                    view.itemconfigure("captured", outline="#8ef5cd", width=4)
        else:
            slot = self._refresh_table(incoming=card)
            assert slot is not None

        preview = CardView(self, card=card, compact=slot is not None and slot.compact)
        self._flight = preview
        name, verb = ("Vous", "jouez") if player == 0 else ("L’IA", "joue")
        self.status_var.set(f"{name} {verb} {card}…")

        def frame(index: int) -> None:
            # Cible recalculée à chaque image : la case fraîchement posée (ou une
            # table remise en page) n'a sa géométrie qu'après le layout Tk.
            if slot is not None:
                end_x, end_y = self._center_of(slot)
            else:
                end_x, end_y = self._capture_landing(capture)
            if index < self.FLIGHT_FRAMES:
                progress = 1 - (1 - index / (self.FLIGHT_FRAMES - 1)) ** 2
                preview.place(
                    x=round(start_x + (end_x - start_x) * progress),
                    y=round(start_y + (end_y - start_y) * progress),
                    anchor="center",
                )
                self._anim_job = self.after(self.FRAME_MS, frame, index + 1)
                return
            if slot is not None:
                preview.place(in_=slot, x=0, y=0, relx=0.5, rely=0.5, anchor="center")
                self._anim_job = self.after(
                    self.LAND_MS, self._finish_play, player, card, capture
                )
            else:
                preview.place(x=round(end_x), y=round(end_y), anchor="center")
                self._anim_job = self.after(
                    self.READ_MS, self._fly_to_pile, player, card, capture,
                    end_x, end_y,
                )

        frame(0)
        # Canvas.lift raises items; use the widget method for the moving card.
        tk.Misc.tkraise(preview)

    def _capture_landing(self, capture: tuple[Card, ...]) -> tuple[float, float]:
        """Où poser la carte jouée : à cheval sur la proie la plus basse.

        Vingt pixels à cheval seulement : le rang et l'enseigne de chaque
        proie restent lisibles pendant la pause de lecture. Sur la proie la
        plus basse, pas au milieu du groupe : une somme étalée sur plusieurs
        colonnes doit garder la carte jouée sur une proie réelle.
        """
        views = [
            view for view in self.table_frame.winfo_children()
            if isinstance(view, CardView) and view.card in capture
        ]
        lowest = max(
            views, key=lambda view: view.winfo_rooty() + view.winfo_height()
        )
        center_x, center_y = self._center_of(lowest)
        # 36 = 56 (demi-carte) - 20 (chevauchement)
        return center_x, center_y + lowest.winfo_height() / 2 + 36

    def _fly_to_pile(
        self,
        player: int,
        card: Card,
        capture: tuple[Card, ...],
        land_x: float,
        land_y: float,
    ) -> None:
        """La carte jouée et ses proies s'envolent ensemble vers le pli du preneur."""
        preview = self._flight
        assert preview is not None
        floats, starts = [preview], [(land_x, land_y)]
        for view in list(self.table_frame.winfo_children()):
            if isinstance(view, CardView) and view.card in capture:
                center = self._center_of(view)
                twin = CardView(self, card=view.card, compact=view.compact)
                twin.place(x=round(center[0]), y=round(center[1]), anchor="center")
                tk.Misc.tkraise(twin)
                floats.append(twin)
                starts.append(center)
                # Vide la case sans replier la table pendant l'envol.
                view.delete("all")
        self._floats = floats
        end_x, end_y = self._pile_landing(player)

        def frame(index: int) -> None:
            if index < self.PILE_FRAMES:
                progress = (index / (self.PILE_FRAMES - 1)) ** 2
                for mover, (start_x, start_y) in zip(floats, starts):
                    mover.place(
                        x=round(start_x + (end_x - start_x) * progress),
                        y=round(start_y + (end_y - start_y) * progress),
                        anchor="center",
                    )
                self._anim_job = self.after(self.FRAME_MS, frame, index + 1)
                return
            self._finish_play(player, card, capture)

        frame(0)

    def _pile_landing(self, player: int) -> tuple[float, float]:
        """Le dos supérieur du pli : l'offset 0 est dessiné en dernier (voir _draw_stack)."""
        pile = self.pile_views[player]
        return (
            pile.winfo_rootx() - self.winfo_rootx()
            + self.STACK_X + self.stack_back.width() / 2,
            pile.winfo_rooty() - self.winfo_rooty()
            + self.STACK_Y + self.stack_back.height() / 2,
        )

    def _finish_play(
        self, player: int, card: Card, capture: tuple[Card, ...]
    ) -> None:
        self._stop_play_animation()
        self._apply_play(player, card, capture)

    def _stop_play_animation(self) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        for view in [*self._floats, self._flight]:
            if view is not None and view.winfo_exists():
                view.destroy()
        self._floats = []
        self._flight = None

    def destroy(self) -> None:
        self._stop_play_animation()
        self._clear_flash()
        super().destroy()

    # Journal, annonces, dialogues

    def _log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _flash(self, message: str) -> None:
        self._clear_flash()
        self.flash_var.set(message)
        self._flash_job = self.after(1800, self._clear_flash)

    def _clear_flash(self) -> None:
        if self._flash_job is not None:
            self.after_cancel(self._flash_job)
            self._flash_job = None
        self.flash_var.set("")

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
        self._clear_flash()
        self._announce_round()
        self.refresh()
        if self.game.turn == 1:
            self._schedule_ai()

    def _new_game(self) -> None:
        self._close_dialog()
        self._stop_play_animation()
        self._generation += 1
        self.game = Game()
        self.ai = make_ai(self.level)
        self._announced_last_deal = False
        self._clear_flash()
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
