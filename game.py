import pygame
import sys
import copy
import re
import tkinter as tk
from tkinter import filedialog
from datetime import datetime

PIECES = {
    "I5": [(0, 0), (0, -1), (0, 1), (0, -2), (0, 2)],
    "L5": [(0, 0), (0, 1), (0, 2), (0, -1), (1, -1)],
    "N":  [(0, 0), (1, 0), (1, -1), (0, 1), (0, 2)],
    "Y":  [(0, 0), (1, 0), (0, -1), (0, 1), (0, 2)],
    "Z5": [(0, 0), (0, -1), (1, -1), (0, 1), (-1, 1)],
    "F":  [(0, 0), (0, -1), (-1, -1), (0, 1), (1, 0)],
    "P":  [(0, 0), (0, -1), (0, 1), (1, 0), (1, 1)],
    "X":  [(0, 0), (0, -1), (0, 1), (1, 0), (-1, 0)],
    "T5": [(0, 0), (0, -1), (0, 1), (1, -1), (-1, -1)],
    "V5": [(0, 0), (0, -1), (0, -2), (1, 0), (2, 0)],
    "U":  [(0, 0), (-1, 0), (-1, -1), (1, 0), (1, -1)],
    "W":  [(0, 0), (0, 1), (-1, 1), (1, 0), (1, -1)],
    "I4": [(0, 0), (0, -1), (0, -2), (0, 1)],
    "T4": [(0, 0), (-1, 0), (1, 0), (0, -1)],
    "L4": [(0, 0), (0, 1), (1, 1), (0, -1)],
    "Z4": [(0, 0), (1, 0), (0, 1), (-1, 1)],
    "O":  [(0, 0), (1, 0), (1, 1), (0, 1)],
    "I3": [(0, 0), (0, -1), (0, 1)],
    "V3": [(0, 0), (1, 0), (0, -1)],
    "2":  [(0, 0), (0, 1)],
    "1":  [(0, 0)],
}

def draw_rect_alpha(surface, color, rect):
    shape_surf = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
    pygame.draw.rect(shape_surf, color, shape_surf.get_rect())
    surface.blit(shape_surf, rect)

def draw_glossy_cell(surface, rect, color):
    pygame.draw.rect(surface, color, rect)
    highlight_rect_top = pygame.Rect(rect.left + 2, rect.top + 2,
                                     rect.width - 4, 2)
    highlight_rect_right = pygame.Rect(rect.right - 4, rect.top + 2,
                                       2, rect.height - 4)
    highlight_rect_bottom = pygame.Rect(rect.left + 2, rect.bottom - 4,
                                        rect.width - 4, 2)
    highlight_rect_left = pygame.Rect(rect.left + 2, rect.top + 2,
                                      2, rect.height - 4)
    draw_rect_alpha(surface, (255, 255, 255), highlight_rect_top)
    draw_rect_alpha(surface, (255, 255, 255), highlight_rect_right)
    draw_rect_alpha(surface, (0, 0, 0, 128), highlight_rect_bottom)
    draw_rect_alpha(surface, (0, 0, 0, 128), highlight_rect_left)

def normalize(coords):
    min_x = min(x for x, _ in coords)
    min_y = min(y for _, y in coords)
    return tuple(sorted((x - min_x, y - min_y) for x, y in coords))

def generate_orientations(pieces):
    orientations = {}       # name -> list of unique normalized coordinate tuples
    shape_to_piece = {}     # normalized coordinate tuple -> piece name (for O(1) move parsing)

    for name, base in pieces.items():
        unique = set()
        curr = base
        for _ in range(4):
            unique.add(normalize(curr))
            unique.add(normalize([(-x, y) for x, y in curr]))  # Mirror
            curr = [(-y, x) for x, y in curr]                  # Rotate 90°
        orientations[name] = sorted(unique)
        for shape in unique:
            shape_to_piece[shape] = name

    return orientations, shape_to_piece

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption("Blokus")
        self.clock = pygame.time.Clock()
        self.running = True

        self.rows = 20  # Number of rows
        self.cols = 20  # Number of cols
        self.grid_size = 20  # Pixel size
        self.grid_invisible_border = 4  # Extra space around the border to prevent out of index errors.
        self.grid_width = self.cols * self.grid_size
        self.grid_height = self.rows * self.grid_size
        self.offset_x = (self.screen.get_width() - self.grid_width) // 2
        self.offset_y = (self.screen.get_height() - self.grid_height) // 2

        self.grid = [[0 for _ in range(self.cols + 2 * self.grid_invisible_border)] for _ in range(self.rows + 2 * self.grid_invisible_border)]

        # Define game pieces as lists of coordinate offsets
        self.str_idx = 0
        self.coords_idx = 1
        self.five_pieces = [
            ("I5", [[0, 0], [0, -1], [0, 1], [0, -2], [0, 2]]),  # 5-long
            ("L5", [[0, 0], [0, 1], [0, 2], [0, -1], [1, -1]]),  # 1-methylbutane
            ("N", [[0, 0], [1, 0], [1, -1], [0, 1], [0, 2]]),  # Z long
            ("Y", [[0, 0], [1, 0], [0, -1], [0, 1], [0, 2]]),  # 2-methylbutane
            ("Z5", [[0, 0], [0, -1], [1, -1], [0, 1], [-1, 1]]),  # 1, 3-dimethylpropane/long s shape
            ("F", [[0, 0], [0, -1], [-1, -1], [0, 1], [1, 0]]),  # 1, 2-dimethylpropane
            ("P", [[0, 0], [0, -1], [0, 1], [1, 0], [1, 1]]),  # Square with one extra-shaped
            ("X", [[0, 0], [0, -1], [0, 1], [1, 0], [-1, 0]]),  # Plus-shaped
            ("T5", [[0, 0], [0, -1], [0, 1], [1, -1], [-1, -1]]),  # T-shaped
            ("V5", [[0, 0], [0, -1], [0, -2], [1, 0], [2, 0]]),  # L-shaped
            ("U", [[0, 0], [-1, 0], [-1, -1], [1, 0], [1, -1]]),  # U-shaped
            ("W", [[0, 0], [0, 1], [-1, 1], [1, 0], [1, -1]]),  # W-shaped/ Stair climbing to the right
        ]

        self.four_pieces = [
            ("I4", [[0, 0], [0, -1], [0, -2], [0, 1]]), # 4-long
            ("T4", [[0, 0], [-1, 0], [1, 0], [0, -1]]), # T-Shaped 4 cells
            ("L4", [[0, 0], [0, 1], [1, 1], [0, -1]]),   # L-Shaped 4 cells
            ("Z4", [[0, 0], [1, 0], [0, 1], [-1, 1]]),   # Z-Shaped 4 cells
            ("O", [[0, 0], [1, 0], [1, 1], [0, 1]]),   # Square 4 cells origin at top-left
        ]

        self.three_pieces = [
            ("I3", [[0, 0], [0, -1], [0, 1]]), # 3-long
            ("V3", [[0, 0], [1, 0], [0, -1]]), # V-Shaped
        ]

        self.two_pieces = [
            ("2", [[0, 0], [0, 1]]), # 2-long
        ]

        self.one_piece = [
            ("1", [[0, 0]]), # single cell
        ]

        # Initialize player pieces lists
        # Warning: index 0 is unused/None to match player numbers 1-4
        self.pieces_player_int = self.five_pieces + self.four_pieces + self.three_pieces + self.two_pieces + self.one_piece  # All pieces for Player
        # pieces_player = copy.deepcopy(five_pieces)  # Only five-cell pieces for testing
        self.pieces_players = [[]] + [copy.deepcopy(self.pieces_player_int) for _ in range(4)]  # Create separate copies for each of the 4 players

        self.turn_count = 0
        self.move_history = []

        self.player_turn = 1  # 1 for Player 1, 4 for Player 4
        self.player_colors = [None, "B", "Y", "R", "G"]

        self.current_piece_index = 0
        self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])  # Starting with the first for player 1

        self.hovered_cell = None  # To track hovered cells
        self.hovered_cells = []  # To track all hovered cells for the current piece
        self.piece_hitboxes = []
        self.history_button_hitboxes = []
        self.history_scroll = 0
        self.inventory_font = pygame.font.Font(None, 14)
        self.inventory_label_font = pygame.font.Font(None, 18)
        self.history_font = pygame.font.Font(None, 14)
        self.history_button_font = pygame.font.Font(None, 16)

        self.starting_corners = {
            1: (0, 0), # Top-Left
            2: (self.cols - 1, 0),  # Top-Right
            3: (self.cols - 1, self.rows - 1), # Bottom-Right
            4: (0, self.rows - 1), # Bottom-Left
        }
        self.placeable_corners = [[]] + [[self.starting_corners[p]] for p in range(1, 5)]  # To track placeable cornering spaces for all players

        # Define colors
        self.color_background = (31, 41, 51)  # Coal background
        self.color_board_fill = (245, 245, 240)  # Light gray board fill
        self.color_board_lines = (205, 213, 225)  # Light gray grid lines
    
        color_placed_B = (37, 99, 235)  # Blue for Player 1
        color_placed_Y = (250, 204, 21)  # Yellow for Player 2
        color_placed_R = (220, 38, 38)  # Red for Player 3
        color_placed_G = (22, 163, 74)  # Green for Player 
        self.color_placed = {
            "B": color_placed_B,
            "Y": color_placed_Y,
            "R": color_placed_R,
            "G": color_placed_G
        }

        color_hover_B = (37, 99, 235)  # Light Blue for Player 1
        color_hover_Y = (250, 204, 21)  # Light Yellow for Player 2
        color_hover_R = (220, 38, 38)  # Light Red for Player 3
        color_hover_G = (22, 163, 74)  # Light Green for Player 4
        self.color_hover = {
            "B": color_hover_B,
            "Y": color_hover_Y,
            "R": color_hover_R,
            "G": color_hover_G
        }
        self.color_hover_fill = (245, 245, 240)  # Light gray for hover fill
        self.color_hover_blocked = (100, 100, 100)  # Gray for blocked hover

        color_corner_highlightB = (163, 180, 255)  # for Player 1 corner highlight
        color_corner_highlightY = (160, 159, 106)  # Dark Yellow for Player 2 corner highlight
        color_corner_highlightR = (183, 101, 101)  # Dark Red for Player 3 corner highlight
        color_corner_highlightG = (125, 209, 149)  #   Dark Green for Player 4 corner highlight
        self.color_corner_highlight = {
            "B": color_corner_highlightB,
            "Y": color_corner_highlightY,
            "R": color_corner_highlightR,
            "G": color_corner_highlightG
        }
        self.color_corner_highlight_fill = (255, 255, 255)  # Gray for corner highlight fill

        self.KEYBINDS = {
            "switch_piece_forward": pygame.K_RIGHT,
            "switch_piece_backward": pygame.K_LEFT,
            "rotate_ccw": pygame.K_DOWN,
            "rotate_cw": pygame.K_UP,
            "flip_piece": pygame.K_RSHIFT,
            "pass": pygame.K_p
        }

    def to_sgf(self):
        nodes = "".join(f";{m['color']}[{m['notation']}]" for m in self.move_history)
        return f"(;GM[Blokus]{nodes})"

    def save_to_file(self):
        """Open a native save dialog and write the current SGF history."""
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        initial_file = datetime.now().strftime("%Y-%m-%d_%H-%M-%S.sgf")
        filename = filedialog.asksaveasfilename(
            parent=root,
            initialfile=initial_file,
            defaultextension=".sgf",
            filetypes=[("SGF files", "*.sgf"), ("All files", "*.*")]
        )
        root.destroy()
        if not filename:
            return False
        with open(filename, "w", encoding="utf-8") as file:
            file.write(self.to_sgf())
        return True

    def load_from_file(self):
        """Open a native load dialog and reset the game from the selected SGF."""
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        filename = filedialog.askopenfilename(
            parent=root,
            filetypes=[("SGF files", "*.sgf"), ("All files", "*.*")]
        )
        root.destroy()
        if not filename:
            return False
        self.reset_from_sgf(filename, start_at="end")
        return True

    def get_piece_coords(self, piece):
        """Return coordinate offsets from either a named or unnamed piece."""
        if isinstance(piece, tuple) and len(piece) == 2 and isinstance(piece[self.str_idx], str):
            return piece[self.coords_idx]
        return piece

    def get_piece_name(self, piece):
        """Return a piece name from a named piece, or an empty label for raw coords."""
        if isinstance(piece, tuple) and len(piece) == 2 and isinstance(piece[self.str_idx], str):
            return piece[self.str_idx]
        return ""

    def draw_history_piece(self, cells, origin_x, origin_y, color):
        # Normalize absolute board cells to preserve the exact placed orientation.
        min_x = min(x for x, _ in cells)
        min_y = min(y for _, y in cells)
        cell_size = 6
        for x, y in cells:
            cell_rect = pygame.Rect(origin_x + (x - min_x) * cell_size,
                                    origin_y + (y - min_y) * cell_size,
                                    cell_size - 1, cell_size - 1)
            draw_glossy_cell(self.screen, cell_rect, color)

    def run(self):
        while self.running:
            self.events()
            self.update()
            self.draw()
            self.clock.tick(60)  # Limit to 60 frames per second

        pygame.quit()
        sys.exit()

    def coords_to_notation(self, cells):
        """Converts [(x, y), ...] board cells to canonical notation like 'a20,b20,b19'."""
        # Sort bottom-to-top (row 1..20), then left-to-right (col a..t)
        ordered = sorted(cells, key=lambda c: (self.rows - c[1], c[0]))
        return ",".join(f"{chr(ord('a') + x)}{self.rows - y}" for x, y in ordered)

    def notation_to_coords(self, move_str):
        """Parses 'a20,b20,b19' back into [(x, y), ...] board indices."""
        if not move_str or move_str.lower() == "pass":
            return []
        coords = []
        for token in move_str.split(","):
            x = ord(token[0].lower()) - ord('a')
            y = self.rows - int(token[1:])
            coords.append((x, y))
        return coords

    def history_from_sgf(self, sgf_string):
        """Parse Blokus SGF into player colors and existing move-history records."""
        if not isinstance(sgf_string, str) or not sgf_string.strip():
            raise ValueError("SGF string must not be empty")

        move_history = []
        pieces_players = [[]] + [copy.deepcopy(self.pieces_player_int) for _ in range(4)]
        _, shape_to_piece = generate_orientations(PIECES)
        board = [[0 for _ in range(self.cols)] for _ in range(self.rows)]
        starting_corners = {
            1: (0, 0),
            2: (self.cols - 1, 0),
            3: (self.cols - 1, self.rows - 1),
            4: (0, self.rows - 1),
        }
        placeable_corners = [[]] + [[starting_corners[p]] for p in range(1, 5)]

        nodes = re.findall(r";([^;]*)", sgf_string)
        if not nodes:
            raise ValueError("SGF contains no nodes")

        parsed_nodes = [
            re.findall(r"([A-Z]+)\[((?:\\.|[^\]])*)\]", node)
            for node in nodes
        ]
        canonical_colors = ["B", "Y", "R", "G"]
        inferred_colors = []
        for properties in parsed_nodes:
            for prop, _ in properties:
                if prop in canonical_colors and prop not in inferred_colors:
                    inferred_colors.append(prop)
        inferred_colors.extend(color for color in canonical_colors if color not in inferred_colors)
        player_map = {color: player for player, color in enumerate(inferred_colors, 1)}
        player_colors = [None] + inferred_colors

        for properties in parsed_nodes:
            for prop, value in properties:
                value = value.replace(r"\]", "]").replace(r"\[", "[")
                if prop == "GM":
                    if value.lower() != "blokus":
                        raise ValueError(f"Unsupported game type: {value}")
                    continue
                if prop not in player_map:
                    continue

                player = player_map[prop]
                notation = value
                cells = self.notation_to_coords(notation)
                piece_index = None
                piece_offsets = None
                if cells:
                    shape = normalize(cells)
                    piece_name = shape_to_piece.get(shape)
                    if piece_name is None:
                        raise ValueError(f"Unknown piece shape in move: {notation}")
                    piece_index = next((
                        i for i, piece in enumerate(pieces_players[player])
                        if self.get_piece_name(piece) == piece_name
                    ), None)
                    if piece_index is None:
                        raise ValueError(f"Piece not in inventory: {piece_name}")
                    piece_offsets = pieces_players[player].pop(piece_index)

                move_history.append({
                    "turn": len(move_history),
                    "player": player,
                    "color": prop,
                    "notation": notation,
                    "cells": cells,
                    "piece_index": piece_index,
                    "piece_offsets": piece_offsets,
                    "prev_corners": [set(c) for c in placeable_corners],
                })

                for x, y in cells:
                    board[y][x] = player
                replay = copy.copy(self)
                replay.grid = board
                replay.turn_count = len(move_history) - 1
                replay.update_placeable_corners()
                placeable_corners = [set(c) for c in replay.placeable_corners]

        return player_colors, move_history

    def reset_from_sgf(self, sgf_file, start_at="end"):
        """Load an SGF file and reset the live game at history start or end."""
        if start_at not in ("beginning", "end"):
            raise ValueError("start_at must be 'beginning' or 'end'")

        with open(sgf_file, "r", encoding="utf-8") as file:
            sgf_string = file.read()
        player_colors, move_history = self.history_from_sgf(sgf_string)

        self.pieces_players = [[]] + [copy.deepcopy(self.pieces_player_int) for _ in range(4)]
        self.grid = [[0 for _ in range(self.cols + 2 * self.grid_invisible_border)]
                     for _ in range(self.rows + 2 * self.grid_invisible_border)]
        self.player_colors = player_colors
        self.move_history = move_history
        self.turn_count = 0
        self.player_turn = 1
        self.placeable_corners = [[]] + [
            [self.starting_corners[player]] for player in range(1, 5)
        ]

        if start_at == "end":
            for move in move_history:
                player = move["player"]
                if move["piece_offsets"] is not None:
                    self.place_cells(move["cells"], player)
                    self.pieces_players[player].pop(move["piece_index"])
                self.turn_count += 1
                self.player_turn = (player % 4) + 1
            self.update_placeable_corners()

        self.refresh_current_piece()
        self.hovered_cell = None
        self.hovered_cells = []
        return True
    
    def rotate_piece(self, piece, clockwise=True):
        if clockwise:
            return [[-y, x] for x, y in piece]
        else:
            return [[y, -x] for x, y in piece]
        
    def flip_piece(self, piece):
        return [[-x, y] for x, y in piece]

    def cell_placeable(self, cell, player):
        """Returns whether a cell is placeable by a player.
        
        Args:
            cell: Coordinates of the targetted cell.
            player (int): Player in consideration.

        Returns:
            A boolean indicating whether the cell is placeable.
        """
        x = cell[0]
        y = cell[1]

        if x < 0 or x >= self.cols or y < 0 or y >= self.rows:
            return False  # Out of bounds
        
        if self.grid[y][x] != 0:
            return False  # Cell already occupied
        
        # Check adjacent cells for side contact
        adjacent_offsets = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        for adj in adjacent_offsets:
            adj_x = x + adj[0]
            adj_y = y + adj[1]
            if 0 <= adj_x < self.cols and 0 <= adj_y < self.rows:
                if self.grid[adj_y][adj_x] == player:
                    return False  # Side contact with own pieces
        return True

    def cell_cornering(self, cell, player):
        """Returns whether a cell is cornered by a piece of the player.
                
        Args:
            cell: Coordinates of the targetted cell.
            player (int): Player in consideration.

        Returns:
            A boolean indicating whether the cell is placeable.
        """
        x = cell[0]
        y = cell[1]

        # Check diagonal cells for corner contact or for first move
        diagonal_offsets = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        for diag in diagonal_offsets:
            diag_x = x + diag[0]
            diag_y = y + diag[1]
            if 0 <= diag_x < self.cols and 0 <= diag_y < self.rows:
                if self.grid[diag_y][diag_x] == player:
                    return True  # Valid corner contact

        # Check for first move cornering
        if self.turn_count < 4:
            start_x, start_y = self.starting_corners[player]
            if (x, y) == (start_x, start_y):
                return True

        return False

    def can_place_piece(self, piece, grid_x, grid_y, player):
        cornering = False
        for offset in piece:
            x = grid_x + offset[0]
            y = grid_y + offset[1]

            if not self.cell_placeable((x, y), player):
                return False

            if self.cell_cornering((x, y), player):
                cornering = True
        
        # Check cornering rule
        if cornering == False:
            return False
        
        return True

    def can_place_cells(self, cells, player):
        cornering = False
        for x, y in cells:
            if not self.cell_placeable((x, y), player):
                return False

            if self.cell_cornering((x, y), player):
                cornering = True
        
        # Check cornering rule
        if cornering == False:
            return False
        return True
    
    def place_piece(self, piece, grid_x, grid_y, player):
        for offset in piece:
            x = grid_x + offset[0]
            y = grid_y + offset[1]
            self.grid[y][x] = player

    def place_cells(self, cells, player):
        for x, y in cells:
            self.grid[y][x] = player

    def update_placeable_corners(self):
        # Recalculate placeable corners
        self.placeable_corners = [[] for _ in range(5)]  # Initialize list for each player
        for player in range(1, 5):
            for y in range(self.rows):
                for x in range(self.cols):
                    if self.can_place_piece([[0, 0]], x, y, player):   # Dummy call to trigger corner checks
                        self.placeable_corners[player].append((x, y))
    
    def refresh_current_piece(self):
        # Reset current piece to first available piece for the new player
        self.current_piece_index = 0
        if self.pieces_players[self.player_turn]:
            self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])
        else:
            self.current_piece = None  # No pieces left for this player

    def record_move(self, player, piece_index, placed_cells):
        """Records a piece placement and updates board, inventory, and corners."""
        # 1. Place on board
        self.place_cells(placed_cells, player)
        
        # 2. Remove piece from player's available inventory
        removed_piece = self.pieces_players[player].pop(piece_index)

        # 3. Save move record (keep a snapshot of corners for effortless undo)
        move_dict = {
            "turn": self.turn_count,
            "player": player,
            "color": self.player_colors[player],
            "notation": self.coords_to_notation(placed_cells),  # e.g. "a20,b20,b19"
            "cells": list(placed_cells),
            "piece_index": piece_index,
            "piece_offsets": removed_piece,
            "prev_corners": [set(c) for c in self.placeable_corners],
        }

        if len(self.move_history) == self.turn_count:  # We are going into unseen territory.
            self.move_history.append(move_dict)
        elif len(self.move_history) > self.turn_count:
            move_dict_prev = self.move_history[self.turn_count]
            if move_dict_prev["notation"] == move_dict["notation"]:  # If we are making the same move as in the history.
                pass
            else:
                self.move_history[self.turn_count] = move_dict
                # Delete the history past this move.
                self.move_history = self.move_history[:self.turn_count + 1]

        # 4. Update corners for all players (since placing blocks opponents' corners too)
        self.update_placeable_corners()

        # 5. Advance turn
        self.turn_count += 1
        self.player_turn = (self.player_turn % 4) + 1

        # 6. Refresh the current piece.
        self.refresh_current_piece()

    def record_pass(self, player):
        """Records a pass turn when the player cannot place any piece."""
        move_dict = {
            "turn": self.turn_count,
            "player": player,
            "color": self.player_colors[player],
            "notation": "",  # Empty string represents a pass in SGF
            "cells": [],
            "piece_index": None,
            "piece_offsets": None,
            "prev_corners": [set(c) for c in self.placeable_corners],
        }

        if len(self.move_history) == self.turn_count:  # We are going into unseen territory.
            self.move_history.append(move_dict)
        elif len(self.move_history) > self.turn_count:
            move_dict_prev = self.move_history[self.turn_count - 1]
            if move_dict_prev["notation"] == move_dict["notation"]:  # If we are making the same move as in the history.
                pass
            else:
                self.move_history[self.turn_count] = move_dict
                # Delete the history past this move.
                self.move_history = self.move_history[:self.turn_count + 1]

        self.update_placeable_corners()
        self.turn_count += 1
        self.player_turn = (self.player_turn % 4) + 1
        self.refresh_current_piece()

    def undo_last_move(self):
        """Reverts the most recent move or pass."""
        if not self.move_history:
            return False

        if (self.turn_count - 1) < 0:
            return False
        
        last = self.move_history[self.turn_count - 1]
        player = last["player"]

        # 1. Clear cells back to Neutral (0) if it wasn't a pass
        for x, y in last["cells"]:
            self.grid[y][x] = 0

        # 2. Return the piece to its exact original index in the player's inventory
        if last["piece_offsets"] is not None:
            self.pieces_players[player].insert(last["piece_index"], last["piece_offsets"])

        # 3. Restore corner sets and turn pointers
        self.placeable_corners = last["prev_corners"]
        self.turn_count = last["turn"]
        self.player_turn = player
        self.refresh_current_piece()
        return True

    def redo_last_move(self):
        """Reapplies the next move or pass from the current history position."""
        if not self.move_history or self.turn_count >= len(self.move_history):
            return False

        # turn_count is the next history index, so this entry is the redo target.
        next_move = self.move_history[self.turn_count]
        player = next_move["player"]

        # Passes have no cells or piece to restore.
        if next_move["piece_offsets"] is not None:
            self.place_cells(next_move["cells"], player)
            self.pieces_players[player].pop(next_move["piece_index"])

        self.update_placeable_corners()
        self.turn_count += 1
        self.player_turn = (player % 4) + 1
        self.refresh_current_piece()
        return True

    def go_to_history_start(self):
        # undo_last_move returns False when the history position reaches the start.
        while self.undo_last_move():
            pass

    def go_to_history_end(self):
        # redo_last_move returns False when the history position reaches the end.
        while self.redo_last_move():
            pass
    
    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            
            if event.type == pygame.KEYDOWN:
                # Switch piece
                if event.key == self.KEYBINDS["switch_piece_forward"]:  # Switch to next piece
                    self.current_piece_index = (self.current_piece_index + 1) % len(self.pieces_players[self.player_turn])
                    self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])
                if event.key == self.KEYBINDS["switch_piece_backward"]:  # Switch to previous piece
                    self.current_piece_index = (self.current_piece_index - 1) % len(self.pieces_players[self.player_turn])
                    self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])

                # Rotate piece on key press
                if event.key == self.KEYBINDS["rotate_ccw"]:  # Rotate counter-clockwise
                    self.current_piece = self.rotate_piece(self.current_piece, clockwise=False)
                if event.key == self.KEYBINDS["rotate_cw"]:  # Rotate clockwise
                    self.current_piece = self.rotate_piece(self.current_piece, clockwise=True)
                if event.key == self.KEYBINDS["flip_piece"]:  # Flip piece
                    self.current_piece = self.flip_piece(self.current_piece)

                # Pass
                if event.key == self.KEYBINDS["pass"]:
                    self.record_pass(self.player_turn)

                # REDO MOVE
                mods = pygame.key.get_mods()
                if event.key == pygame.K_RCTRL:
                    self.redo_last_move()
                if event.key == pygame.K_y and mods & pygame.KMOD_CTRL:
                    self.redo_last_move()

                # UNDO MOVE
                if event.key == pygame.K_z and mods & pygame.KMOD_CTRL:
                    self.undo_last_move()

            if event.type == pygame.MOUSEWHEEL:
                # Right-side wheel scrolls history; left-side wheel switches pieces.
                if pygame.mouse.get_pos()[0] >= self.offset_x + self.grid_width:
                    if event.y > 0:
                        self.history_scroll -= 1
                    elif event.y < 0:
                        self.history_scroll += 1
                else:
                    if event.y > 0:  # Scroll up
                        self.current_piece_index = (self.current_piece_index - 1) % len(self.pieces_players[self.player_turn])
                        self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])
                    elif event.y < 0:  # Scroll down
                        self.current_piece_index = (self.current_piece_index + 1) % len(self.pieces_players[self.player_turn])
                        self.current_piece = self.get_piece_coords(self.pieces_players[self.player_turn][self.current_piece_index])
            
            # Place piece on mouse click if possible
            if event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = event.pos
                # Right-side clicks control history; left-side clicks select inventory.
                if mouse_x >= self.offset_x + self.grid_width:
                    if event.button == 1:
                        for rect, action in self.history_button_hitboxes:
                            if rect.collidepoint(event.pos):
                                if action == "start":
                                    self.go_to_history_start()
                                elif action == "undo":
                                    self.undo_last_move()
                                elif action == "redo":
                                    self.redo_last_move()
                                elif action == "end":
                                    self.go_to_history_end()
                                elif action == "save":
                                    self.save_to_file()
                                elif action == "load":
                                    self.load_from_file()
                                break
                    continue

                if mouse_x < self.offset_x:
                    if event.button == 1:
                        for rect, piece_index in self.piece_hitboxes:
                            if rect.collidepoint(event.pos):
                                self.current_piece_index = piece_index
                                self.current_piece = self.get_piece_coords(
                                    self.pieces_players[self.player_turn][piece_index]
                                )
                                break
                    continue

                if event.button == 1:  # Left mouse button
                    if self.hovered_cell is not None and self.current_piece is not None:
                        # origin_x, origin_y = self.hovered_cell
                        if self.can_place_cells(self.hovered_cells, self.player_turn):
                            self.record_move(self.player_turn, self.current_piece_index, self.hovered_cells)

                if event.button == 2:  # Middle mouse button
                    self.current_piece = self.flip_piece(self.current_piece)

                if event.button == 3:  # Right mouse button
                    self.current_piece = self.rotate_piece(self.current_piece, clockwise=True)
                         
    def update(self):
        Key = pygame.key.get_pressed()

        mouse_x, mouse_y = pygame.mouse.get_pos()

        grid_x = (mouse_x - self.offset_x) // self.grid_size
        grid_y = (mouse_y - self.offset_y) // self.grid_size
        # print(grid_x, grid_y)

        # Check if the mouse is within the grid bounds
        if -self.grid_invisible_border <= grid_x < self.cols + self.grid_invisible_border and -self.grid_invisible_border <= grid_y < self.rows + self.grid_invisible_border:
            if self.current_piece is not None:
                self.hovered_cell = (grid_x, grid_y)
                self.hovered_cells = [(self.hovered_cell[0] + offset[0], self.hovered_cell[1] + offset[1]) for offset in self.current_piece]

    def draw(self):
        self.screen.fill(self.color_background)  # Fill the screen with background color

        # Draw the board.
        for y in range(self.rows):
            for x in range(self.cols):
                rect = pygame.Rect(self.offset_x + x * self.grid_size, self.offset_y + y * self.grid_size, self.grid_size, self.grid_size)
                
                pygame.draw.rect(self.screen, self.color_board_fill, rect)  # Fill cell background

                # Draw placed pieces
                if self.grid[y][x] > 0:
                    color_letter = self.player_colors[self.grid[y][x]]
                    draw_glossy_cell(self.screen, rect,
                                     self.color_placed[color_letter])
                # Highlight hovered cells
                if (x, y) in self.hovered_cells:
                    if self.grid[y][x] == 0:
                        pygame.draw.rect(self.screen, self.color_hover_fill, rect)  # Light gray fill for hovered cells if unoccupied

                        # Draw placed pieces
                        if self.player_turn > 0:
                            color_letter = self.player_colors[self.player_turn]
                            pygame.draw.rect(self.screen, self.color_hover[color_letter], rect, 3)

                    else:
                        pygame.draw.rect(self.screen, self.color_hover_blocked, rect, 3)  # Gray border for occupied cells

                # Highlight placeable corners
                elif (x, y) in self.placeable_corners[self.player_turn]:
                    pygame.draw.rect(self.screen, self.color_corner_highlight_fill, rect)  # Fill cell background
                    if self.player_turn > 0:
                        color_letter = self.player_colors[self.player_turn]
                        pygame.draw.rect(self.screen, self.color_corner_highlight[color_letter], rect, 4)

                pygame.draw.rect(self.screen, self.color_board_lines, rect, 1)  # Draw grid lines

        # Draw the current player's remaining pieces in clickable side panels.
        self.piece_hitboxes = []
        panel_color = (45, 55, 65)
        slot_color = (55, 65, 75)
        current_color = self.color_placed[self.player_colors[self.player_turn]]
        left_panel = pygame.Rect(0, 0, self.offset_x, self.screen.get_height())
        right_panel = pygame.Rect(self.offset_x + self.grid_width, 0,
                                  self.screen.get_width() - self.offset_x - self.grid_width,
                                  self.screen.get_height())
        pygame.draw.rect(self.screen, panel_color, left_panel)
        pygame.draw.rect(self.screen, panel_color, right_panel)

        label = self.inventory_label_font.render("PIECES", True, (220, 225, 230))
        self.screen.blit(label, (10, 10))

        grid_width = 3 * 60 + 2 * 5
        grid_height = 7 * 45 + 6 * 5
        grid_x = (self.offset_x - grid_width) // 2
        grid_y = (self.screen.get_height() - grid_height) // 2

        for piece_index, piece in enumerate(self.pieces_players[self.player_turn]):
            row = piece_index % 7
            col = piece_index // 7
            slot_rect = pygame.Rect(grid_x + col * 65, grid_y + row * 50, 60, 45)
            self.piece_hitboxes.append((slot_rect, piece_index))
            pygame.draw.rect(self.screen, slot_color, slot_rect)
            if piece_index == self.current_piece_index:
                pygame.draw.rect(self.screen, current_color, slot_rect, 3)
            else:
                pygame.draw.rect(self.screen, (100, 110, 120), slot_rect, 1)

            name = self.get_piece_name(piece)
            if name:
                name_surface = self.inventory_font.render(name, True, (220, 225, 230))
                self.screen.blit(name_surface, (slot_rect.x + 3, slot_rect.y + 2))

            coords = self.get_piece_coords(piece)
            min_x = min(x for x, _ in coords)
            max_x = max(x for x, _ in coords)
            min_y = min(y for _, y in coords)
            max_y = max(y for _, y in coords)
            cell_size = 8
            shape_width = (max_x - min_x + 1) * cell_size
            shape_height = (max_y - min_y + 1) * cell_size
            origin_x = slot_rect.centerx - shape_width // 2 - min_x * cell_size
            origin_y = slot_rect.centery + 7 - shape_height // 2 - min_y * cell_size
            for x, y in coords:
                cell_rect = pygame.Rect(origin_x + x * cell_size,
                                        origin_y + y * cell_size,
                                        cell_size - 1, cell_size - 1)
                draw_glossy_cell(self.screen, cell_rect, current_color)

        history_label = self.inventory_label_font.render("HISTORY", True, (220, 225, 230))
        self.screen.blit(history_label, (self.offset_x + self.grid_width + 10, 10))
        pygame.draw.line(self.screen, (100, 110, 120),
                         (self.offset_x + self.grid_width + 10, 40),
                         (self.screen.get_width() - 10, 40))

        visible_rows = 10
        row_height = 40
        history_rect = pygame.Rect(self.offset_x + self.grid_width + 5, 85,
                                   self.screen.get_width() - self.offset_x - self.grid_width - 10,
                                   400)
        pygame.draw.rect(self.screen, slot_color, history_rect)
        pygame.draw.rect(self.screen, (100, 110, 120), history_rect, 1)
        divider_x = history_rect.right - 45
        pygame.draw.line(self.screen, (100, 110, 120),
                         (divider_x, history_rect.y),
                         (divider_x, history_rect.bottom))
        for row in range(visible_rows + 1):
            line_y = history_rect.y + row * row_height
            pygame.draw.line(self.screen, (80, 90, 100),
                             (history_rect.x, line_y),
                             (history_rect.right, line_y))

        history_scroll_max = max(0, len(self.move_history) - visible_rows)
        self.history_scroll = max(0, min(self.history_scroll, history_scroll_max))
        # current_index is the last applied move; entries after it are redo candidates.
        current_index = self.turn_count - 1
        for row in range(visible_rows):
            history_index = self.history_scroll + row
            if history_index >= len(self.move_history):
                break
            move = self.move_history[history_index]
            row_rect = pygame.Rect(history_rect.x, history_rect.y + row * row_height,
                                   history_rect.width, row_height)
            if history_index == current_index:
                pygame.draw.rect(self.screen, (65, 75, 85), row_rect)
                pygame.draw.rect(self.screen, self.color_placed[self.player_colors[move['player']]], row_rect, 1)
            notation = move["notation"] or "PASS"
            text = f"{history_index + 1}. {self.player_colors[move['player']]} {notation}"
            if history_index == current_index:
                text_color = (255, 255, 255)
                text = f"> {text}"
            elif history_index < self.turn_count:
                text_color = (220, 225, 230)
            else:
                text_color = (120, 125, 130)
            text_surface = self.history_font.render(text, True, text_color)
            self.screen.blit(text_surface,
                             (history_rect.x + 5, history_rect.y + row * row_height + 8))

            if move["cells"]:
                # The placed cells preserve the exact rotation/flip configuration.
                cells = move["cells"]
                shape_origin_x = history_rect.right - 35
                shape_origin_y = history_rect.y + row * row_height + 5
                if history_index <= current_index:
                    shape_color = self.color_placed[self.player_colors[move["player"]]]
                else:
                    shape_color = (120, 125, 130)
                self.draw_history_piece(cells, shape_origin_x, shape_origin_y, shape_color)

        if history_scroll_max > 0:
            # Keep the scrollbar thumb proportional to the visible history window.
            scrollbar_x = history_rect.right - 7
            scrollbar_height = history_rect.height
            thumb_height = max(10, int(scrollbar_height * visible_rows / len(self.move_history)))
            thumb_y = history_rect.y + int(
                (scrollbar_height - thumb_height) * self.history_scroll / history_scroll_max
            )
            pygame.draw.rect(self.screen, (100, 110, 120),
                             (scrollbar_x, history_rect.y, 5, scrollbar_height))
            pygame.draw.rect(self.screen, (0, 0, 0),
                             (scrollbar_x, thumb_y, 5, thumb_height))

        self.history_button_hitboxes = []
        file_button_labels = [("save", "SAVE"), ("load", "LOAD")]
        file_button_width = 95
        file_button_y = 500
        for index, (action, label) in enumerate(file_button_labels):
            button_rect = pygame.Rect(self.offset_x + self.grid_width + 2 + index * 100,
                                      file_button_y, file_button_width, 45)
            self.history_button_hitboxes.append((button_rect, action))
            pygame.draw.rect(self.screen, slot_color, button_rect)
            pygame.draw.rect(self.screen, (100, 110, 120), button_rect, 1)
            label_surface = self.history_button_font.render(label, True, (220, 225, 230))
            self.screen.blit(label_surface,
                             (button_rect.centerx - label_surface.get_width() // 2,
                              button_rect.centery - label_surface.get_height() // 2))

        # << goes to start, < undo, > redo, >> goes to end.
        button_labels = [("start", "<<"), ("undo", "<"), ("redo", ">"), ("end", ">>")]
        button_width = 45
        button_y = 545
        for index, (action, label) in enumerate(button_labels):
            button_rect = pygame.Rect(self.offset_x + self.grid_width + 2 + index * 50,
                                      button_y, button_width, 45)
            self.history_button_hitboxes.append((button_rect, action))
            pygame.draw.rect(self.screen, slot_color, button_rect)
            pygame.draw.rect(self.screen, (100, 110, 120), button_rect, 1)
            label_surface = self.history_button_font.render(label, True, (220, 225, 230))
            self.screen.blit(label_surface,
                             (button_rect.centerx - label_surface.get_width() // 2,
                              button_rect.centery - label_surface.get_height() // 2))

        pygame.display.flip()  # Update the display