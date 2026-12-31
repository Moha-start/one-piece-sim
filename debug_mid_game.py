import asyncio
import websockets

from classes import Game
from game import handler as game_handler

# Global debug lobby registry
lobbies = {}


class DebugGame(Game):
    def __init__(self):
        super().__init__()
        self.active_player_index = 0
        self.turn_number = 5  # Set to a later turn
        self.current_phase = "MainPhase"

    def force_mid_game_state(self):
        """Forces the board into a mid-game state for testing and prints the status."""
        print("\n" + "=" * 50)
        print("[DEBUG] 🛠️ INJECTING MID-GAME BOARD STATE...")
        print("=" * 50)

        p1 = self.players[0]
        p2 = self.players[1]

        # --- MANIPULATE PLAYER 1 ---
        for _ in range(min(2, len(p1.life))):
            p1.life.get()  # Took some damage
        p1.don_deck = [4, 3, 3]  # 4 usable, 3 tapped, 3 left in deck

        # Move up to 2 Character cards (fallback to any non-Stage/Event if needed) from Hand to Character Area
        p1_char_keys = [
            cid for cid, card in p1.hand.items()
            if (card.category or "").lower() == "character"
        ][:2]
        for key in p1_char_keys:
            card = p1.hand.pop(key)
            card.is_tapped = False
            p1.character_area[card.id] = card

        # --- MANIPULATE PLAYER 2 ---
        if not p2.life.is_empty():
            p2.life.get()
        p2.don_deck = [2, 6, 2]  # 2 usable, 6 tapped, 2 left in deck

        # Move 1 Character card from Hand to Character Area and tap it
        p2_char_keys = [
            cid for cid, card in p2.hand.items()
            if (card.category or "").lower() == "character"
        ][:1]
        for key in p2_char_keys:
            card = p2.hand.pop(key)
            card.is_tapped = True  # Simulating it attacked last turn
            p2.character_area[card.id] = card

        # --- TERMINAL VERIFICATION PRINTOUT ---
        for i, p in enumerate([p1, p2]):
            print(f"\n---> PLAYER {i + 1}: {p.name} <---")
            print(f"Life: {len(p.life)}")
            print(f"DON!! (Usable/Tapped/Deck): {p.don_deck}")
            print(f"Cards in Hand: {len(p.hand)} | Trash: {len(p.trash)}")
            print(f"Stage: {p.stage_area.name if p.stage_area else 'None'}")
            print(f"Characters on Board ({len(p.character_area)}/5):")

            if not p.character_area:
                print("  [None]")
            for char_card in p.character_area.values():
                state = "TAPPED" if char_card.is_tapped else "ACTIVE"
                print(
                    f"  - {char_card.name} | Power: {char_card.current_power} "
                    f"| Cost: {char_card.current_cost} [{state}]"
                )

        print("\n" + "=" * 50)
        print("[DEBUG] ✅ INJECTION COMPLETE. SENDING TO FRONTEND...")
        print("=" * 50 + "\n")


async def handler(websocket):
    await game_handler(
        websocket,
        game_factory=DebugGame,
        on_match_ready=lambda match: match.force_mid_game_state(),
        lobby_registry=lobbies,
    )


async def main():
    print("Starting Mid-Game Debug Server on ws://0.0.0.0:8765")
    async with websockets.serve(handler, "0.0.0.0", 8765):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())