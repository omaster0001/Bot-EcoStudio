import discord
from discord.ext import commands
import yaml
import asyncio

intents = discord.Intents.default()
intents.guilds = True
intents.message_content = True
intents.members = True

class Bot(discord.Bot):
    def __init__(self):
        super().__init__(intents=intents)
        self.carregar_extensoes_sync()

    def carregar_extensoes_sync(self):
        extensoes = [
            'Sistemas.ticket'
        ]
        
        for extensao in extensoes:
            try:
                self.load_extension(extensao)
                print(f"✅ Extensão '{extensao}' carregada com sucesso!")
            except discord.ExtensionAlreadyLoaded:
                print(f"⚠️ Extensão '{extensao}' já estava carregada")
            except discord.ExtensionNotFound:
                print(f"❌ Extensão '{extensao}' não encontrada")
            except discord.ExtensionFailed as e:
                print(f"❌ Erro ao carregar extensão '{extensao}': {e}")
            except Exception as e:
                print(f"❌ Erro inesperado ao carregar '{extensao}': {e}")

bot = Bot()

def carregar_token():
    try:
        with open('token.yml', 'r', encoding='utf-8') as arquivo:
            config = yaml.safe_load(arquivo)
            return config.get('token')
    except FileNotFoundError:
        print("❌ Arquivo 'token.yml' não encontrado!")
        return None
    except yaml.YAMLError as e:
        print(f"❌ Erro ao ler token.yml: {e}")
        return None

def carregar_config():
    try:
        with open('Configs/config.yml', 'r', encoding='utf-8') as arquivo:
            config = yaml.safe_load(arquivo)
            return config
    except FileNotFoundError:
        print("❌ Arquivo 'Configs/config.yml' não encontrado!")
        return None
    except yaml.YAMLError as e:
        print(f"❌ Erro ao ler Configs/config.yml: {e}")
        return None

@bot.event
async def on_ready():
    print(f"✅ Bot ligado como {bot.user}")
    
    config = carregar_config()
    if config:
        await definir_status(config)

async def definir_status(config):
    try:
        status_config = config.get('status', {})
        tipo = status_config.get('tipo')
        texto = status_config.get('texto')
        
        if not tipo or not texto:
            return
        
        if tipo == 'jogando':
            atividade = discord.Game(texto)
        elif tipo == 'ouvindo':
            atividade = discord.Activity(type=discord.ActivityType.listening, name=texto)
        elif tipo == 'assistindo':
            atividade = discord.Activity(type=discord.ActivityType.watching, name=texto)
        elif tipo == 'transmitindo':
            url = status_config.get('url')
            if not url:
                return
            atividade = discord.Streaming(name=texto, url=url)
        else:
            return
        
        await bot.change_presence(status=discord.Status.online, activity=atividade)
    except Exception as e:
        print(f"⚠️ Erro ao definir status: {e}")

def main():
    token = carregar_token()
    
    if not token:
        print("❌ Token não encontrado!")
        return
    
    if token.strip() == "":
        print("❌ Token está vazio!")
        return
    
    try:
        bot.run(token)
    except discord.LoginFailure:
        print("❌ Falha no login - Token inválido!")
    except discord.HTTPException as e:
        print(f"❌ Erro HTTP: {e}")
    except KeyboardInterrupt:
        print("👋 Bot desligado pelo usuário")
    except Exception as e:
        print(f"❌ Erro inesperado: {e}")

if __name__ == "__main__":
    main()