from random import shuffle
import uuid
from logOut import *
from random import randint
import json
import asyncio



class Pile:
    def __init__(self):
        self.pile = []
        self.size = 0

    def is_empty(self):
        return self.size == 0
    
    def add(self, element):
        self.pile.append(element)
        self.size += 1

    def get(self, place="S"):
        if self.is_empty():
            raise IndexError("Cannot take an element from an empty pile.")
        
        self.size -= 1
        if place == "S":
            return self.pile.pop(-1)
        else:                
            return self.pile.pop(0)

    def __str__(self):
        # Improved formatting to prevent massive console spam
        return f"Pile (Size: {self.size})"
    
    def __len__(self):
        return self.size

class Card:
    def __init__(self, name, img, category, cost, attributes, power, counter, colors, types, effect, trigger):
        # Static/Printed properties
        self.name = name
        self.img = img
        self.category = category
        self.attributes = attributes
        self.counter = counter
        self.colors = colors
        self.types = types
        self.effect = effect
        self.trigger = trigger
        self.is_tapped = False
        self.id = uuid.uuid4()

        # Base stats
        self.base_cost = cost if cost is not None else 0
        self.base_power = power if power is not None else 0

        # Current state stats
        self.current_cost = self.base_cost
        self.current_power = self.base_power
        self.attached_don = 0

    @property
    def tapped(self):
        return self.is_tapped

    @tapped.setter
    def tapped(self, value):
        self.is_tapped = bool(value)

    def reset_end_of_turn(self):
        """Resets temporary buffs/debuffs at the end of the turn."""
        self.current_cost = self.base_cost
        self.current_power = self.base_power + (self.attached_don * 1000)

    def __str__(self):
        """Returns a detailed, multi-line view of the card."""
        colors = "/".join(self.colors) if isinstance(self.colors, list) else self.colors
        types = ", ".join(self.types) if isinstance(self.types, list) else self.types

        return (
            f"=== {self.name} ===\n"
            f"[{colors} {self.category}] - {types}\n"
            f"Stats: {self.current_power} Power | {self.current_cost} Cost | {self.counter} Counter\n"
            f"Attached DON!!: {self.attached_don}\n"
            f"Effect: {self.effect}\n"
            f"Trigger: {self.trigger if self.trigger else 'None'}\n"
            f"==================="
        )


def convert_card(liste_cards: list) -> tuple[Pile, Card]:
    cards_copy = list(liste_cards)
    shuffle(cards_copy)
    leader = None
    pile = Pile()
    for card_init in cards_copy:
        card = Card(
            card_init.get('card_name') or card_init.get('name', 'Unknown'),
            card_init.get('img', ''),
            card_init.get('category_name') or card_init.get('category', 'Unknown'),
            card_init.get('cost', 0),
            card_init.get('attributes', ''),
            card_init.get('power', 0),
            card_init.get('counter', 0),
            card_init.get('colors', []),
            card_init.get('types', []),
            card_init.get('effect', ''),
            card_init.get('trigger', '')
        )
        if card.category == "Leader":
            leader = card
        else:
            pile.add(card)

    return pile, leader


class Player:
    def __init__(self, name, deck):
        self.name = name
        self.deck, self.leader = convert_card(deck)

        # Draw starting hand (5 cards)
        initial_draw = min(5, len(self.deck))
        self.hand = {card.id: card for card in (self.deck.get() for _ in range(initial_draw))}

        # Draw life cards from deck into a Pile matching leader's base_cost (life value)
        self.life = Pile()
        life_count = self.leader.base_cost if self.leader else 0
        for _ in range(min(life_count, len(self.deck))):
            self.life.add(self.deck.get())

        # Board Zones
        self.character_area = {}  # Max 5 CharacterCards
        self.stage_area = None    # Max 1 StageCard
        # DON as [usable, tapped, remaining]
        self.don_deck = [0, 0, 10]
        self.active_don = []
        self.trash = []

    @staticmethod
    def _parse_card_id(card_id):
        if isinstance(card_id, uuid.UUID):
            return card_id
        if isinstance(card_id, str):
            try:
                return uuid.UUID(card_id)
            except (ValueError, AttributeError, TypeError):
                return None
        return None

    def _move_to_trash(self, card: Card):
        if card.attached_don > 0:
            self.don_deck[1] += card.attached_don
            card.attached_don = 0
        card.is_tapped = False
        card.reset_end_of_turn()
        self.trash.append(card)

    def take_life_damage(self):
        """Takes the top card from the life pile into hand. Returns the card, or None if life is empty."""
        if self.life.is_empty():
            return None
        card = self.life.get()
        self.hand[card.id] = card
        return card

    def play_character(self, cardId):
        if len(self.character_area) >= 5:
            print("[PYTHON] Character area is full, try later")
            return False
        card_uuid = self._parse_card_id(cardId)
        if card_uuid is None or card_uuid not in self.hand:
            print(f"[PYTHON] Card {cardId} not found in hand")
            return False

        card: Card = self.hand[card_uuid]
        if (card.category or "").lower() != "character":
            print(f"[PYTHON] Card {card.name} is a {card.category}, not a Character")
            return False

        cost = card.current_cost if card.current_cost is not None else 0
        if cost <= self.don_deck[0]:
            card = self.hand.pop(card_uuid)
            self.character_area[card.id] = card
            print(f"Player {self.name} played character {card_uuid}")
            self.don_deck[0] -= cost
            self.don_deck[1] += cost
            return True
        else:
            print("Not enough DON!")
            return False

    def play_stage(self, cardId):
        card_uuid = self._parse_card_id(cardId)
        if card_uuid is None or card_uuid not in self.hand:
            print(f"[PYTHON] Stage card {cardId} not found in hand")
            return False

        card: Card = self.hand[card_uuid]
        if (card.category or "").lower() != "stage":
            print(f"[PYTHON] Card {card.name} is a {card.category}, not a Stage")
            return False

        cost = card.current_cost if card.current_cost is not None else 0
        if cost > self.don_deck[0]:
            print("Not enough DON!")
            return False

        card = self.hand.pop(card_uuid)
        if self.stage_area is not None:
            self._move_to_trash(self.stage_area)
        self.stage_area = card
        self.don_deck[0] -= cost
        self.don_deck[1] += cost
        print(f"Player {self.name} played stage {card_uuid}")
        return True

    def use_event(self, card_id):
        card_uuid = self._parse_card_id(card_id)
        if card_uuid is None or card_uuid not in self.hand:
            print(f"[PYTHON] Event card {card_id} not found in hand")
            return False

        card: Card = self.hand[card_uuid]
        if (card.category or "").lower() != "event":
            print(f"[PYTHON] Card {card.name} is a {card.category}, not an Event")
            return False

        cost = card.current_cost if card.current_cost is not None else 0
        if cost > self.don_deck[0]:
            print("Not enough DON!")
            return False

        card = self.hand.pop(card_uuid)
        self._move_to_trash(card)
        self.don_deck[0] -= cost
        self.don_deck[1] += cost
        print(f"Player {self.name} used event {card_uuid}")
        return True

    def trash_card(self, card_id):
        card_uuid = self._parse_card_id(card_id)
        if card_uuid is None:
            return False

        if card_uuid in self.hand:
            card = self.hand.pop(card_uuid)
            self._move_to_trash(card)
            return True

        if card_uuid in self.character_area:
            card = self.character_area.pop(card_uuid)
            self._move_to_trash(card)
            return True

        if self.stage_area is not None and self.stage_area.id == card_uuid:
            card = self.stage_area
            self.stage_area = None
            self._move_to_trash(card)
            return True

        return False

    def toggle_rest(self, card_id):
        card_uuid = self._parse_card_id(card_id)
        if card_uuid is None:
            return False

        if self.leader is not None and self.leader.id == card_uuid:
            self.leader.is_tapped = not self.leader.is_tapped
            return True

        if card_uuid in self.character_area:
            card = self.character_area[card_uuid]
            card.is_tapped = not card.is_tapped
            return True

        if self.stage_area is not None and self.stage_area.id == card_uuid:
            self.stage_area.is_tapped = not self.stage_area.is_tapped
            return True

        return False

    def attach_don(self, card_id, amount=1):
        card_uuid = self._parse_card_id(card_id)
        if card_uuid is None:
            return False

        try:
            amount = int(amount)
        except (TypeError, ValueError):
            return False

        if amount < 1 or self.don_deck[0] < amount:
            return False

        target = None
        if self.leader is not None and self.leader.id == card_uuid:
            target = self.leader
        elif card_uuid in self.character_area:
            target = self.character_area[card_uuid]

        if target is None:
            return False

        self.don_deck[0] -= amount
        target.attached_don += amount
        target.current_power += amount * 1000
        return True

    def use_stage_effect(self, card_id):
        card_uuid = self._parse_card_id(card_id)
        if card_uuid is None:
            return False
        if self.stage_area is None or self.stage_area.id != card_uuid:
            return False
        if self.stage_area.is_tapped:
            return False

        self.stage_area.is_tapped = True
        return True

    def start_new_turn(self, turn_number):
        returned_don = 0

        # Untap, return attached DON, and reset end-of-turn stats on leader, characters, and stage
        if self.leader is not None:
            returned_don += self.leader.attached_don
            self.leader.attached_don = 0
            self.leader.is_tapped = False
            self.leader.reset_end_of_turn()

        for card in self.character_area.values():
            returned_don += card.attached_don
            card.attached_don = 0
            card.is_tapped = False
            card.reset_end_of_turn()

        if self.stage_area is not None:
            returned_don += self.stage_area.attached_don
            self.stage_area.attached_don = 0
            self.stage_area.is_tapped = False
            self.stage_area.reset_end_of_turn()

        # Reset tapped DON and returned attached DON into usable DON
        usable, tapped, remaining = self.don_deck
        usable += tapped + returned_don
        tapped = 0

        # Add +1 DON on turn 1, +2 DON on subsequent turns, capped at 10 total
        don_to_add = 1 if turn_number == 1 else 2
        don_to_add = min(don_to_add, remaining, max(0, 10 - usable))
        usable += don_to_add
        remaining -= don_to_add
        self.don_deck = [usable, tapped, remaining]

        # Draw 1 card after turn 1
        if turn_number > 1:
            self.draw_card()

    def draw_card(self):
        if not self.deck.is_empty():
            card = self.deck.get()
            self.hand[card.id] = card
            return True
        else:
            return False

    def __str__(self):
        """Returns a snapshot of the player's board and zones."""
        leader_name = self.leader.name if self.leader else "No Leader"
        return (
            f"Player: {self.name} | Leader: {leader_name} (Life: {len(self.life)})\n"
            f"Hand: {len(self.hand)} | Deck: {len(self.deck)} | Trash: {len(self.trash)}\n"
            f"DON!!: {self.don_deck[0]} Usable / {self.don_deck[1]} Tapped / {self.don_deck[2]} in Deck\n"
            f"Characters on Board: {len(self.character_area)}/5"
        )


class Game:
    def __init__(self,):
        self.players = []
        self.active_player_index = randint(0, 1)
        self.turn_number = 1
        self.current_phase = "RefreshPhase"
        self.connected_clients = set()  # Store WebSocket connections
        self.client_players = {}        # Map websocket -> player_name
        self.temps = []

    async def broadcast_event(self, event_type, payload):
        """Sends an event to all connected frontend clients."""
        if not self.connected_clients:
            return

        message = json.dumps({
            "type": event_type,
            "data": payload
        })

        # Send the JSON string to all connected websockets
        await asyncio.gather(
            *[client.send(message) for client in list(self.connected_clients)],
            return_exceptions=True
        )

    async def broadcast_board_update(self, event_type="BOARD_UPDATE"):
        """Sends a personalized board state to each connected client."""
        if not self.connected_clients:
            return

        tasks = []
        for client in list(self.connected_clients):
            viewer_name = self.client_players.get(client, "")
            payload = self.start_game_board(viewer_name=viewer_name)
            message = json.dumps({
                "type": event_type,
                "data": payload
            })
            tasks.append(client.send(message))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def resolve_attack(self, attacker_id, target_id=None):
        """Resolves an attack by the active player's leader or character against the opponent."""
        if len(self.players) < 2:
            return False, "Match has not started yet."

        attacker_player = self.players[self.active_player_index]
        defender_player = self.players[(self.active_player_index + 1) % 2]

        attacker_uuid = attacker_player._parse_card_id(attacker_id)
        if attacker_uuid is None:
            return False, "Invalid attacker card ID."

        attacker_card = None
        if attacker_player.leader is not None and attacker_player.leader.id == attacker_uuid:
            attacker_card = attacker_player.leader
        elif attacker_uuid in attacker_player.character_area:
            attacker_card = attacker_player.character_area[attacker_uuid]

        if attacker_card is None:
            return False, "Attacker not found on your board."
        if attacker_card.is_tapped:
            return False, "Attacker is already rested."

        # Determine target (default to opponent's leader if omitted)
        target_is_leader = False
        target_card = None
        if target_id is None:
            if defender_player.leader is None:
                return False, "Opponent has no leader to attack."
            target_card = defender_player.leader
            target_is_leader = True
        else:
            target_uuid = defender_player._parse_card_id(target_id)
            if target_uuid is None:
                return False, "Invalid target card ID."
            if defender_player.leader is not None and defender_player.leader.id == target_uuid:
                target_card = defender_player.leader
                target_is_leader = True
            elif target_uuid in defender_player.character_area:
                candidate = defender_player.character_area[target_uuid]
                if not candidate.is_tapped:
                    return False, "Can only attack rested characters."
                target_card = candidate
            else:
                return False, "Target not found on opponent's board."

        # Rest attacker and resolve combat power comparison
        attacker_card.is_tapped = True
        damage_dealt = 0
        target_destroyed = False
        winner = None

        if attacker_card.current_power >= target_card.current_power:
            if target_is_leader:
                damage_dealt = 1
                if defender_player.life.is_empty():
                    winner = attacker_player.name
                else:
                    defender_player.take_life_damage()
            else:
                defender_player.trash_card(target_card.id)
                target_destroyed = True

        return True, {
            "attacker": str(attacker_card.id),
            "attacker_name": attacker_card.name,
            "target": str(target_card.id),
            "target_name": target_card.name,
            "player_name": attacker_player.name,
            "damage_dealt": damage_dealt,
            "target_destroyed": target_destroyed,
            "winner": winner,
        }

    async def execute_attack(self, attacker_id, target_id=None):
        ok, result = self.resolve_attack(attacker_id, target_id)
        if not ok:
            return False, result
        await self.broadcast_event("ATTACK_RESOLVED", result)
        await self.broadcast_board_update("BOARD_UPDATE")
        return True, result

    async def attach_don(self, card_id, amount=1):
        if len(self.players) < 2:
            return False, "Match has not started yet."
        active_player = self.players[self.active_player_index]
        if not active_player.attach_don(card_id, amount=amount):
            return False, "Cannot attach DON!! (not enough usable DON!! or invalid target)."
        await self.broadcast_event("DON_ATTACHED", {
            "card_id": str(card_id),
            "amount": int(amount),
            "player_name": active_player.name,
        })
        await self.broadcast_board_update("BOARD_UPDATE")
        return True, None

    @staticmethod
    def serialize_card(card: Card, location: str):
        return {
            "id": str(card.id),
            "img": card.img,
            "cost": card.current_cost,
            "power": card.current_power,
            "nb_don": card.attached_don,
            "is_tapped": card.is_tapped,
            "location": location,
            "type": card.category,
        }

    def serialize_player(self, player: Player, player_index: int, hide_hand: bool = False):
        leader_data = None
        if player.leader is not None:
            leader_data = {
                "id": str(player.leader.id),
                "img": player.leader.img,
                "power": player.leader.current_power,
                "nb_don": player.leader.attached_don,
                "is_tapped": player.leader.is_tapped,
                "location": "leader",
                "type": player.leader.category,
            }

        stage_data = None
        if player.stage_area is not None:
            stage_data = self.serialize_card(player.stage_area, "stage")

        characters = [
            self.serialize_card(card, "character")
            for card in player.character_area.values()
        ]

        if hide_hand:
            hand = [
                {
                    "id": str(card.id),
                    "location": "hand",
                }
                for card in player.hand.values()
            ]
        else:
            hand = [
                self.serialize_card(card, "hand")
                for card in player.hand.values()
            ]

        return {
            "name": player.name,
            "cardBackImg": "normal.png",
            "donImg": "DON.png",
            "stageImg": stage_data,
            "trashCount": len(player.trash),
            "trashTopImg": player.trash[-1].img if player.trash else None,
            "lifeCount": len(player.life),
            "donCards": list(player.don_deck),
            "leader": leader_data,
            "characters": characters,
            "hand": hand,
            "is_active": (self.active_player_index == player_index),
            "turn_number": self.turn_number,
        }

    def start_game_board(self, viewer_name=None):
        return [
            self.serialize_player(
                player,
                idx,
                hide_hand=(viewer_name is not None and player.name != viewer_name),
            )
            for idx, player in enumerate(self.players)
        ]
 

# Example Execution
