import discord
from discord.ext import commands
import yt_dlp
import asyncio
from collections import deque
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# =========================
# BOT SETUP
# =========================
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# =========================
# YTDL CONFIG
# =========================
ytdl_format_options = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'source_address': '0.0.0.0',
    'default_search': 'ytsearch',
    'extract_flat': False,
    'cookiefile': 'cookies.txt' if os.path.exists('cookies.txt') else None,
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn',
}

ffmpeg_bass_boost = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn -af "bass=g=10,dynaudnorm=f=200"',
}

ffmpeg_nightcore = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn -af "asetrate=44100*1.25,aresample=44100"',
}

ffmpeg_vaporwave = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn -af "asetrate=44100*0.8,aresample=44100,atempo=1.0"',
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

# =========================
# GLOBAL STATE
# =========================
song_queue = deque()
current_context = None
current_volume = 1.0
loop_mode = False
current_song = None
autoplay_mode = True
filter_mode = "Normal"

# =========================
# COLORS & EMOJIS
# =========================
COLOR_MAIN    = discord.Color.from_rgb(88, 101, 242)   # Discord Blurple
COLOR_SUCCESS = discord.Color.from_rgb(87, 242, 135)   # Green
COLOR_ERROR   = discord.Color.from_rgb(237, 66, 69)    # Red
COLOR_WARN    = discord.Color.from_rgb(254, 231, 92)   # Yellow
COLOR_NOW     = discord.Color.from_rgb(255, 115, 250)  # Pink/Purple

FILTER_ICONS = {
    "Normal":     "🎵",
    "Bass Boost": "🔊",
    "Nightcore":  "🌙",
    "Vaporwave":  "🌊",
}

# =========================
# PROGRESS BAR
# =========================
def create_progress_bar(position, duration, size=12):
    if not duration:
        return "▬▬▬▬▬▬▬▬▬▬▬▬🔘"
    filled = int(size * position / duration)
    bar = "━" * filled + "🔘" + "─" * (size - filled)
    return bar

def format_duration(seconds):
    if not seconds:
        return "Live"
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def get_ffmpeg_opts():
    if filter_mode == "Bass Boost":
        return ffmpeg_bass_boost
    elif filter_mode == "Nightcore":
        return ffmpeg_nightcore
    elif filter_mode == "Vaporwave":
        return ffmpeg_vaporwave
    return ffmpeg_options

# =========================
# NOW PLAYING EMBED
# =========================
async def send_play_embed(ctx, track):
    duration = track.get('duration', 0)
    duration_str = format_duration(duration)
    filter_icon = FILTER_ICONS.get(filter_mode, "🎵")

    embed = discord.Embed(color=COLOR_NOW, timestamp=datetime.utcnow())

    embed.set_author(
        name="♪  NexoBeat  •  Now Playing",
        icon_url="https://cdn-icons-png.flaticon.com/512/727/727245.png"
    )

    title = track.get('title', 'Unknown')
    url   = track.get('webpage_url', track.get('url', ''))

    embed.description = (
        f"### [{title}]({url})\n\n"
        f"```\n"
        f"0:00  {create_progress_bar(0, duration or 1)}  {duration_str}\n"
        f"```"
    )

    embed.add_field(name="👤 Requested By",   value=f"{ctx.author.mention}",                    inline=True)
    embed.add_field(name="⏱️ Duration",        value=f"`{duration_str}`",                         inline=True)
    embed.add_field(name="🎤 Artist",          value=f"`{track.get('uploader', 'YouTube')}`",     inline=True)
    embed.add_field(name=f"{filter_icon} Filter", value=f"`{filter_mode}`",                      inline=True)
    embed.add_field(name="🔊 Volume",          value=f"`{int(current_volume * 100)}%`",           inline=True)
    embed.add_field(name="📋 Queue",           value=f"`{len(song_queue)}` songs ahead",          inline=True)
    embed.add_field(name="🔁 Loop",            value="Enabled ✅" if loop_mode else "Disabled ❌", inline=True)
    embed.add_field(name="🤖 AutoPlay",        value="On ✅" if autoplay_mode else "Off ❌",       inline=True)

    if track.get('thumbnail'):
        embed.set_image(url=track['thumbnail'])

    embed.set_footer(text="NexoBeat Premium  •  Use buttons to control")

    view = PremiumMusicView(ctx)
    await ctx.send(embed=embed, view=view)

# =========================
# QUEUE EMBED
# =========================
def build_queue_embed():
    embed = discord.Embed(
        title="📋  NexoBeat Queue",
        color=COLOR_MAIN,
        timestamp=datetime.utcnow()
    )

    if current_song:
        dur = format_duration(current_song.get('duration', 0))
        embed.add_field(
            name="▶️  Now Playing",
            value=f"**{current_song['title']}** `{dur}`",
            inline=False
        )

    if song_queue:
        lines = []
        for i, s in enumerate(list(song_queue)[:10]):
            dur = format_duration(s.get('duration', 0))
            lines.append(f"`{i+1:02d}.` **{s['title']}** `{dur}`")
        if len(song_queue) > 10:
            lines.append(f"*...and {len(song_queue)-10} more*")
        embed.add_field(name="🎵  Up Next", value="\n".join(lines), inline=False)
    else:
        embed.add_field(name="📭  Up Next", value="*Queue is empty*", inline=False)

    embed.add_field(name="🔁 Loop",    value="✅ On"  if loop_mode    else "❌ Off", inline=True)
    embed.add_field(name="🤖 AutoPlay",value="✅ On"  if autoplay_mode else "❌ Off", inline=True)
    embed.add_field(name="🔊 Volume",  value=f"`{int(current_volume*100)}%`",         inline=True)
    embed.set_footer(text="NexoBeat Premium Queue System")
    return embed

# =========================
# MUSIC CONTROL BUTTONS
# =========================
class PremiumMusicView(discord.ui.View):

    def __init__(self, ctx):
        super().__init__(timeout=None)
        self.ctx = ctx

    # ── Row 0: Playback ──────────────────────────────────────────────
    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary, row=0)
    async def restart(self, interaction, button):
        vc = self.ctx.voice_client
        if vc and current_song:
            vc.stop()
            # Re-queue current at front
            song_queue.appendleft(current_song)
            await interaction.response.send_message("⏮️ Restarting song...", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing is playing!", ephemeral=True)

    @discord.ui.button(emoji="⏸️", style=discord.ButtonStyle.primary, row=0, custom_id="pause_btn")
    async def pause_resume(self, interaction, button):
        vc = self.ctx.voice_client
        if not vc:
            return await interaction.response.send_message("Not in VC!", ephemeral=True)
        if vc.is_playing():
            vc.pause()
            button.emoji = "▶️"
            button.style = discord.ButtonStyle.success
            await interaction.response.edit_message(view=self)
            await interaction.followup.send("⏸️ Paused", ephemeral=True)
        elif vc.is_paused():
            vc.resume()
            button.emoji = "⏸️"
            button.style = discord.ButtonStyle.primary
            await interaction.response.edit_message(view=self)
            await interaction.followup.send("▶️ Resumed", ephemeral=True)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.primary, row=0)
    async def skip(self, interaction, button):
        vc = self.ctx.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            await interaction.response.send_message("⏭️ Skipped!", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing to skip!", ephemeral=True)

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def stop(self, interaction, button):
        vc = self.ctx.voice_client
        if vc:
            song_queue.clear()
            vc.stop()
            await interaction.response.send_message("⏹️ Stopped & queue cleared.", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing is playing!", ephemeral=True)

    @discord.ui.button(emoji="🔁", style=discord.ButtonStyle.secondary, row=0)
    async def loop_toggle(self, interaction, button):
        global loop_mode
        loop_mode = not loop_mode
        button.style = discord.ButtonStyle.success if loop_mode else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(
            "🔁 Loop **Enabled**" if loop_mode else "🔁 Loop **Disabled**", ephemeral=True
        )

    # ── Row 1: Volume & Info ─────────────────────────────────────────
    @discord.ui.button(emoji="🔉", style=discord.ButtonStyle.secondary, row=1)
    async def vol_down(self, interaction, button):
        global current_volume
        vc = self.ctx.voice_client
        if vc and vc.source:
            current_volume = max(0.0, round(current_volume - 0.2, 1))
            vc.source.volume = current_volume
            await interaction.response.send_message(f"🔉 Volume: **{int(current_volume*100)}%**", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing playing!", ephemeral=True)

    @discord.ui.button(emoji="🔊", style=discord.ButtonStyle.secondary, row=1)
    async def vol_up(self, interaction, button):
        global current_volume
        vc = self.ctx.voice_client
        if vc and vc.source:
            current_volume = min(2.0, round(current_volume + 0.2, 1))
            vc.source.volume = current_volume
            await interaction.response.send_message(f"🔊 Volume: **{int(current_volume*100)}%**", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing playing!", ephemeral=True)

    @discord.ui.button(emoji="📋", style=discord.ButtonStyle.secondary, row=1)
    async def show_queue(self, interaction, button):
        await interaction.response.send_message(embed=build_queue_embed(), ephemeral=True)

    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def shuffle(self, interaction, button):
        import random
        if len(song_queue) < 2:
            return await interaction.response.send_message("Not enough songs to shuffle!", ephemeral=True)
        q_list = list(song_queue)
        random.shuffle(q_list)
        song_queue.clear()
        song_queue.extend(q_list)
        await interaction.response.send_message("🔀 Queue shuffled!", ephemeral=True)

    @discord.ui.button(emoji="🚪", style=discord.ButtonStyle.danger, row=1)
    async def disconnect(self, interaction, button):
        vc = self.ctx.voice_client
        if vc:
            song_queue.clear()
            await vc.disconnect()
            await interaction.response.send_message("👋 Disconnected!", ephemeral=True)
        else:
            await interaction.response.send_message("Not in a voice channel!", ephemeral=True)

    # ── Row 2: Filters ───────────────────────────────────────────────
    @discord.ui.button(label="Normal", emoji="🎵", style=discord.ButtonStyle.secondary, row=2)
    async def filter_normal(self, interaction, button):
        global filter_mode
        filter_mode = "Normal"
        await interaction.response.send_message("🎵 Filter: **Normal**\n*Restart song to apply!*", ephemeral=True)

    @discord.ui.button(label="Bass", emoji="🔊", style=discord.ButtonStyle.secondary, row=2)
    async def filter_bass(self, interaction, button):
        global filter_mode
        filter_mode = "Bass Boost"
        await interaction.response.send_message("🔊 Filter: **Bass Boost**\n*Restart song to apply!*", ephemeral=True)

    @discord.ui.button(label="Night", emoji="🌙", style=discord.ButtonStyle.secondary, row=2)
    async def filter_nightcore(self, interaction, button):
        global filter_mode
        filter_mode = "Nightcore"
        await interaction.response.send_message("🌙 Filter: **Nightcore**\n*Restart song to apply!*", ephemeral=True)

    @discord.ui.button(label="Vapor", emoji="🌊", style=discord.ButtonStyle.secondary, row=2)
    async def filter_vaporwave(self, interaction, button):
        global filter_mode
        filter_mode = "Vaporwave"
        await interaction.response.send_message("🌊 Filter: **Vaporwave**\n*Restart song to apply!*", ephemeral=True)

    @discord.ui.button(label="AutoPlay", emoji="🤖", style=discord.ButtonStyle.success, row=2)
    async def autoplay_toggle(self, interaction, button):
        global autoplay_mode
        autoplay_mode = not autoplay_mode
        button.style = discord.ButtonStyle.success if autoplay_mode else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(
            "🤖 AutoPlay **Enabled**" if autoplay_mode else "🤖 AutoPlay **Disabled**", ephemeral=True
        )

# =========================
# PLAY NEXT
# =========================
def play_next(error=None):
    global current_song

    if error:
        print(f"[ERROR] Player: {error}")

    if not (current_context and current_context.voice_client):
        return

    vc = current_context.voice_client

    if loop_mode and current_song:
        raw = discord.FFmpegPCMAudio(current_song['url'], **get_ffmpeg_opts())
        vc.play(discord.PCMVolumeTransformer(raw, volume=current_volume), after=play_next)
        asyncio.run_coroutine_threadsafe(
            send_play_embed(current_context, current_song), bot.loop
        )
        return

    if song_queue:
        next_track = song_queue.popleft()
        current_song = next_track
        raw = discord.FFmpegPCMAudio(next_track['url'], **get_ffmpeg_opts())
        vc.play(discord.PCMVolumeTransformer(raw, volume=current_volume), after=play_next)
        asyncio.run_coroutine_threadsafe(
            send_play_embed(current_context, next_track), bot.loop
        )
    else:
        current_song = None

# =========================
# ENQUEUE
# =========================
async def enqueue_song(ctx, query: str):
    global current_context, current_song

    current_context = ctx

    if not ctx.author.voice:
        return await ctx.send(embed=discord.Embed(
            description="❌ আগে একটা Voice Channel-এ যাও!",
            color=COLOR_ERROR
        ))

    vc = ctx.voice_client
    if vc is None:
        vc = await ctx.author.voice.channel.connect()

    status = await ctx.send(embed=discord.Embed(
        description="<a:loading:1> সার্চ হচ্ছে...",
        color=COLOR_MAIN
    ))

    try:
        loop = asyncio.get_event_loop()
        target = query if query.startswith("http") else f"ytsearch:{query}"

        data = await loop.run_in_executor(
            None, lambda: ytdl.extract_info(target, download=False)
        )

        if 'entries' in data:
            if not data['entries']:
                return await status.edit(embed=discord.Embed(
                    description="❌ কিছু পাওয়া গেলো না!", color=COLOR_ERROR
                ))
            data = data['entries'][0]

        await status.delete()

        if vc.is_playing() or vc.is_paused():
            song_queue.append(data)
            dur = format_duration(data.get('duration', 0))
            embed = discord.Embed(color=COLOR_SUCCESS)
            embed.set_author(name="✅  Added to Queue")
            embed.description = (
                f"**[{data['title']}]({data.get('webpage_url', '')})**\n"
                f"⏱️ `{dur}`  •  📋 Position: `#{len(song_queue)}`"
            )
            if data.get('thumbnail'):
                embed.set_thumbnail(url=data['thumbnail'])
            await ctx.send(embed=embed)
        else:
            current_song = data
            raw = discord.FFmpegPCMAudio(data['url'], **get_ffmpeg_opts())
            vc.play(discord.PCMVolumeTransformer(raw, volume=current_volume), after=play_next)
            await send_play_embed(ctx, data)

    except Exception as e:
        print(f"[ERROR] Extraction: {e}")
        await status.edit(embed=discord.Embed(
            description=f"💥 গান লোড হলো না!\n```{str(e)[:200]}```",
            color=COLOR_ERROR
        ))

# =========================
# READY
# =========================
@bot.event
async def on_ready():
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.listening,
            name="!play • NexoBeat 🎵"
        )
    )
    print(f"🔥 NexoBeat Online! Logged in as {bot.user}")

# =========================
# PREFIX COMMANDS
# =========================
@bot.command(name="play", aliases=["p"])
async def cmd_play(ctx, *, query: str):
    await enqueue_song(ctx, query)

@bot.command(name="skip", aliases=["s"])
async def cmd_skip(ctx):
    vc = ctx.voice_client
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
        await ctx.message.add_reaction("⏭️")
    else:
        await ctx.send(embed=discord.Embed(description="❌ কোনো গান বাজছে না!", color=COLOR_ERROR))

@bot.command(name="pause")
async def cmd_pause(ctx):
    vc = ctx.voice_client
    if vc and vc.is_playing():
        vc.pause()
        await ctx.message.add_reaction("⏸️")

@bot.command(name="resume", aliases=["r"])
async def cmd_resume(ctx):
    vc = ctx.voice_client
    if vc and vc.is_paused():
        vc.resume()
        await ctx.message.add_reaction("▶️")

@bot.command(name="stop")
async def cmd_stop(ctx):
    vc = ctx.voice_client
    if vc:
        song_queue.clear()
        vc.stop()
        await ctx.message.add_reaction("⏹️")

@bot.command(name="leave", aliases=["dc"])
async def cmd_leave(ctx):
    vc = ctx.voice_client
    if vc:
        song_queue.clear()
        await vc.disconnect()
        await ctx.message.add_reaction("👋")

@bot.command(name="queue", aliases=["q"])
async def cmd_queue(ctx):
    await ctx.send(embed=build_queue_embed())

@bot.command(name="np", aliases=["nowplaying"])
async def cmd_np(ctx):
    if current_song:
        await send_play_embed(ctx, current_song)
    else:
        await ctx.send(embed=discord.Embed(description="❌ কোনো গান বাজছে না!", color=COLOR_ERROR))

@bot.command(name="volume", aliases=["vol"])
async def cmd_volume(ctx, vol: int):
    global current_volume
    vc = ctx.voice_client
    if not vc:
        return
    current_volume = max(0, min(200, vol)) / 100
    if vc.source:
        vc.source.volume = current_volume
    await ctx.send(embed=discord.Embed(
        description=f"🔊 Volume: **{vol}%**", color=COLOR_SUCCESS
    ))

@bot.command(name="help", aliases=["h"])
async def cmd_help(ctx):
    embed = discord.Embed(
        title="🎵  NexoBeat Commands",
        color=COLOR_MAIN,
        description="Prefix: `!` | Mention: `@NexoBeat play <গান>`"
    )
    embed.add_field(name="🎵 Music", value=(
        "`!play <নাম/URL>` — গান বাজাও\n"
        "`!skip` — পরের গান\n"
        "`!pause` / `!resume` — থামাও/চালাও\n"
        "`!stop` — সব বন্ধ\n"
        "`!leave` — VC থেকে বের হও"
    ), inline=True)
    embed.add_field(name="⚙️ Control", value=(
        "`!queue` — গানের লিস্ট\n"
        "`!np` — এখন কোন গান\n"
        "`!volume <0-200>` — ভলিউম\n"
        "`!help` — এই message"
    ), inline=True)
    embed.add_field(name="🎛️ Buttons", value=(
        "Player এর নিচে buttons দিয়ে\n"
        "⏸️ Pause • ⏭️ Skip • ⏹️ Stop\n"
        "🔁 Loop • 🔀 Shuffle\n"
        "🎵 Normal • 🔊 Bass • 🌙 Night • 🌊 Vapor"
    ), inline=False)
    embed.set_footer(text="NexoBeat Premium Music Bot")
    await ctx.send(embed=embed)

# =========================
# MENTION SUPPORT
# =========================
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    await bot.process_commands(message)

    if bot.user.mentioned_in(message) and not message.content.startswith("!"):
        content = message.content.replace(f'<@{bot.user.id}>', '').strip()
        if not content:
            return
        words = content.split()
        action = words[0].lower()
        ctx = await bot.get_context(message)

        if action == 'play' and len(words) > 1:
            await enqueue_song(ctx, ' '.join(words[1:]))
        elif action in ['skip', 's']:
            await cmd_skip(ctx)
        elif action in ['stop']:
            await cmd_stop(ctx)
        elif action in ['pause']:
            await cmd_pause(ctx)
        elif action in ['resume', 'r']:
            await cmd_resume(ctx)
        elif action in ['leave', 'dc']:
            await cmd_leave(ctx)
        elif action in ['queue', 'q']:
            await cmd_queue(ctx)
        elif action in ['np', 'nowplaying']:
            await cmd_np(ctx)

# =========================
# RUN
# =========================
bot.run(os.getenv("DISCORD_TOKEN"))
