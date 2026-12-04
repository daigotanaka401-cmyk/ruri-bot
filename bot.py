import os
import random
import discord

intents = discord.Intents.default()
intents.message_content = True

client = discord.Client(intents=intents)

# 普段のタメ口返信パターン
NORMAL_REPLIES = [
    'なに？呼んだ？',
    'んー？どしたの？',
    'はいはい、るりだよー。なんか用？',
    '呼んだならさっさと用件言いなよ！',
]

# たまにキレるときの返信パターン
ANGRY_REPLIES = [
    'あーもう！いちいち呼ばないでよ！！うるさい！！',
    'は！？今忙しいんだけど！！空気読んでよね！！',
    '何回呼ぶの！？いい加減にしてよ！！ぷんぷん！！',
    'なによ！文句あるならはっきり言いなさいよ！！',
]

@client.event
async def on_ready():
    print(f'{client.user} としてログインしました！')

@client.event
async def on_message(message):
    # BOT自身の発言には反応しない
    if message.author == client.user:
        return

    # 「こんにちは！」（または「こんにちは」）と言われたら「るりにちは！」と返す
    if 'こんにちは' in message.content:
        await message.channel.send('るりにちは！')
        return

    # 「るり」と呼ばれたときの反応（約30%の確率でキレる）
    if 'るり' in message.content:
        if random.random() < 0.3:
            reply = random.choice(ANGRY_REPLIES)
        else:
            reply = random.choice(NORMAL_REPLIES)
        await message.channel.send(reply)

client.run(os.environ['DISCORD_TOKEN'])
