"""Quick RCON diagnostic test"""
from mcrcon import MCRcon

RCON_HOST = "s22.joinserver.xyz"
RCON_PORT = 25575
RCON_PASSWORD = "7771488999"

print("=== RCON Diagnostic ===")
print(f"Host: {RCON_HOST}:{RCON_PORT}")

try:
    print("\n1. Connecting to RCON...")
    with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
        print("   ✅ Connected!")
        
        print("\n2. Testing 'list' command...")
        resp = mcr.command("list")
        print(f"   Response: {resp}")
        
        print("\n3. Testing 'tellraw @a' (broadcast to all)...")
        import json
        msg = json.dumps([{"text": "[TEST] ", "color": "yellow"}, {"text": "RCON працює!", "color": "green"}])
        resp2 = mcr.command(f"tellraw @a {msg}")
        print(f"   Response: '{resp2}'")
        
        print("\n4. Testing 'say' command...")
        resp3 = mcr.command("say [Маркет] Тест RCON підключення")
        print(f"   Response: '{resp3}'")

except Exception as e:
    print(f"\n   ❌ RCON Error: {e}")
    import traceback
    traceback.print_exc()
