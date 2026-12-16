"""English strings. Keys must mirror ru.py — enforced by a test."""

MESSAGES: dict[str, str] = {
    # ── common ───────────────────────────────────────────────────────
    "app.name": "SocialScore",
    "app.tagline": "Telegram analytics inside Telegram",
    "common.back": "‹ Back",
    "common.back_to_menu": "🏠 Menu",
    "common.cancel": "✖️ Cancel",
    "common.cancelled": "Cancelled.",
    "common.loading": "⏳ Collecting data…",
    "common.no_data": "no data",
    "common.why": "❔ Why no data",
    "common.why_title": "Why there is no data",
    "common.yes": "yes",
    "common.no": "no",
    "common.unknown": "unknown",
    "common.refresh": "🔄 Refresh",
    "common.error": "⚠️ Something went wrong. Please try again shortly.",
    "common.rate_limited": "⏳ Too many requests. Please wait a moment.",
    "common.not_found": "Not found.",

    # ── menu ─────────────────────────────────────────────────────────
    "menu.title": (
        "<b>SocialScore</b>\n"
        "<i>Telegram analytics inside Telegram</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "👋 {name}, pick a section.\n\n"
        "Plan: <b>{plan}</b> · Channels: <b>{channels}</b>"
    ),
    "menu.channels": "📊 Channel analytics",
    "menu.profile": "👤 Profile analysis",
    "menu.rating": "🏆 My rating",
    "menu.compare": "⚖️ Compare channels",
    "menu.history": "📈 Stats history",
    "menu.pro": "⭐ PRO",
    "menu.settings": "⚙️ Settings",
    "menu.help": "❓ Help",
    "cmd.menu": "Main menu",
    "cmd.help": "Help and API limits",
    "cmd.privacy": "What the bot stores",

    # ── start ────────────────────────────────────────────────────────
    "start.greeting": (
        "<b>SocialScore</b>\n"
        "<i>Telegram analytics inside Telegram</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Hello, {name}.\n\n"
        "What this bot does:\n"
        "• statistics for your channels and how they change;\n"
        "• a breakdown of your profile: appearance, gifts, Premium;\n"
        "• a SocialScore rating from 0 to 1000;\n"
        "• side-by-side channel comparison.\n\n"
        "Every number comes from the official Telegram Bot API. "
        "When the API does not expose a metric, the bot says so "
        "instead of inventing a plausible number."
    ),
    "start.added": "Profile created. Welcome.",

    # ── channels ─────────────────────────────────────────────────────
    "channels.title": "📊 <b>Channel analytics</b>",
    "channels.empty": (
        "📊 <b>Channel analytics</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "No channels connected yet.\n\n"
        "To read statistics the bot has to be an administrator "
        "of your channel."
    ),
    "channels.list": "📊 <b>Your channels</b>\n━━━━━━━━━━━━━━━━━━━━",
    "channels.add": "➕ Connect a channel",
    "channels.add_prompt": (
        "<b>Connecting a channel</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "1️⃣ Add <b>{bot}</b> to the channel as an administrator.\n"
        "   Administrator status is what matters: without it Telegram\n"
        "   delivers neither posts nor reaction counters to the bot.\n"
        "   Any single right will do; “Post messages” is the usual pick.\n\n"
        "2️⃣ Send the channel <b>@username</b>, a t.me link,\n"
        "   or simply forward any post from the channel.\n\n"
        "<i>Private channels without a @username can only be connected "
        "by forwarding a post: Bot API cannot resolve invite links.</i>"
    ),
    "channels.checking": "⏳ Checking access and rights…",
    "channels.connected": (
        "✅ <b>Channel connected</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{title}\n"
        "Subscribers right now: <b>{subscribers}</b>\n\n"
        "From now on the bot takes snapshots and computes trends. "
        "The first growth figure appears after the second snapshot "
        "(in about {interval} min)."
    ),
    "channels.already": "This channel is already connected.",
    "channels.limit": (
        "The <b>{plan}</b> plan allows <b>{limit}</b> channel(s).\n"
        "Disconnect one or upgrade to PRO."
    ),
    "channels.detail": (
        "📊 <b>{title}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{username_line}"
        "👥 Subscribers: <b>{subscribers}</b>\n"
        "{growth_block}\n"
        "📝 Posts (seen by bot): <b>{posts}</b>\n"
        "❤️ Reactions total: <b>{reactions}</b>\n"
        "📣 Avg reactions per post: {avg_reactions}\n"
        "⚡️ Engagement: {engagement}\n"
        "👁 Views: {views}\n"
        "🔁 Forwards: {forwards}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🏆 SocialScore: <b>{score}</b> / 1000 · {tier}\n"
        "{quality_line}"
    ),
    "channels.username_line": "🔗 @{username}\n",
    "channels.growth_line": "📈 Growth over {days}d: <b>{absolute}</b> ({percent})",
    "channels.growth_pending": "📈 Growth over {days}d: <i>collecting history</i>",
    "channels.quality_line": "<i>Metrics measured: {percent}% · current ceiling: {max} pts</i>",
    "channels.chart_subs": "📈 Subscribers chart",
    "channels.chart_posts": "📊 Activity chart",
    "channels.top_posts": "🔥 Top posts",
    "channels.remove": "🗑 Disconnect",
    "channels.removed": "Channel disconnected. History kept.",
    "channels.confirm_remove": "Disconnect <b>{title}</b>? History stays in the database.",
    "channels.rights_lost": (
        "⚠️ The bot is no longer an administrator of <b>{title}</b>.\n"
        "Data collection stopped. Restore the rights to resume it."
    ),
    "channels.no_posts_yet": (
        "The bot has not seen a single post in this channel yet.\n"
        "Telegram only delivers posts published after the bot became an admin."
    ),
    "channels.top_posts_title": "🔥 <b>Top posts by reactions</b>\n━━━━━━━━━━━━━━━━━━━━",
    "channels.post_line": "{index}. {date} · ❤️ {reactions}\n<i>{preview}</i>",
    "channels.not_enough_for_chart": (
        "A chart needs at least 2 snapshots.\n"
        "Right now there are <b>{points}</b>. Next snapshot in about {interval} min."
    ),

    # ── profile ──────────────────────────────────────────────────────
    "profile.title": "👤 <b>Profile analysis</b>",
    "profile.intro": (
        "👤 <b>Profile analysis</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "The bot reads profiles through the official Bot API.\n\n"
        "Available for analysis:\n"
        "• <b>your own profile</b> — you have already messaged the bot;\n"
        "• <b>the author of a forwarded message</b> — if they have not "
        "hidden the link to their account in privacy settings.\n\n"
        "An arbitrary person cannot be looked up by @username: Bot API "
        "returns nothing about users who never contacted the bot. "
        "That is a platform limit, not a limit of this bot."
    ),
    "profile.analyze_me": "🔍 Analyse my profile",
    "profile.forward_hint": "📩 Or forward a message from the person here.",
    "profile.card": (
        "👤 <b>{name}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{username_line}"
        "💎 Premium: {premium}\n"
        "🖼 Profile photo: {photo}\n"
        "📝 Bio: {bio}\n"
        "🎂 Birthday: {birthdate}\n"
        "🎨 Appearance: {appearance}\n"
        "📣 Personal channel: {personal_channel}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎁 <b>Gifts</b>\n"
        "{gifts_block}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{telegram_rating_block}"
        "🏆 Profile SocialScore: <b>{score}</b> / 1000 · {tier}\n"
        "{quality_line}"
    ),
    "profile.gifts_none": "No gifts on the profile, or they are hidden by settings.",
    "profile.gifts_block": (
        "Total: <b>{total}</b> · collectible: <b>{unique}</b>\n"
        "Regular: <b>{regular}</b> · worth ≈ <b>{stars}</b> ⭐\n"
        "{rarest_line}"
    ),
    "profile.gifts_rarest": "Rarest: <b>{name}</b> ({rarity} per 1000)",
    "profile.telegram_rating": (
        "⭐ Official Telegram rating: <b>{rating}</b> (level {level})\n"
        "<i>This is Telegram's own Stars-spending metric, not our score.</i>\n"
    ),
    "profile.forwarded_hidden": (
        "The author of this message hides the link to their account in "
        "privacy settings. The profile cannot be analysed — that is "
        "privacy working correctly, not an error."
    ),
    "profile.forwarded_from_channel": (
        "This is a forwarded channel post, not a personal message.\n"
        "Channels live in “📊 Channel analytics”."
    ),
    "profile.appearance_rich": "customised ({count} of {total})",
    "profile.appearance_plain": "default",

    # ── rating ───────────────────────────────────────────────────────
    "rating.title": "🏆 <b>My rating</b>",
    "rating.intro": (
        "🏆 <b>SocialScore</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "A 0–1000 score built from the metrics we can actually measure.\n\n"
        "<b>Tiers</b>\n"
        "🌱 Beginner — 0–199\n"
        "🔹 Amateur — 200–399\n"
        "🔷 Advanced — 400–599\n"
        "💠 Pro — 600–799\n"
        "👑 Elite — 800–949\n"
        "🏆 Legend — 950–1000\n\n"
        "<i>This is SocialScore's own assessment, not an official "
        "Telegram rating.</i>"
    ),
    "rating.my_profile": "👤 Profile rating",
    "rating.my_channels": "📊 Channel ratings",
    "rating.breakdown_title": "📐 <b>How it adds up</b>",
    "rating.component_line": "{status} {name}: <b>{points}</b> / {weight}",
    "rating.component_missing": "{status} {name}: <i>no data</i>",
    "rating.preliminary": (
        "⚠️ <b>Preliminary score.</b> {percent}% of metrics measured.\n"
        "The longer the bot observes the channel, the more accurate it gets."
    ),
    "rating.explain": "📐 How it is calculated",
    "rating.no_subject": "Nothing to score yet: connect a channel or analyse your profile.",

    # ── comparison ───────────────────────────────────────────────────
    "compare.title": "⚖️ <b>Compare channels</b>",
    "compare.need_two": (
        "⚖️ <b>Compare channels</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "At least two connected channels are required.\n"
        "Connected right now: <b>{count}</b>."
    ),
    "compare.pick_first": "Pick the first channel:",
    "compare.pick_second": "Now the second channel:",
    "compare.same_channel": "Pick two different channels.",
    "compare.result": (
        "⚖️ <b>Comparison</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🅰️ {left}\n"
        "🅱️ {right}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{rows}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{verdict}"
    ),
    "compare.row": "{icon} {name}\n   🅰️ {left}  ·  🅱️ {right}",
    "compare.verdict_left": "🏆 Ahead: <b>{name}</b>",
    "compare.verdict_right": "🏆 Ahead: <b>{name}</b>",
    "compare.chart_title": "Comparison: % of the leader per metric",
    "compare.verdict_tie": "🤝 Tie on SocialScore.",
    "compare.pro_only": (
        "⚖️ Channel comparison is part of <b>PRO</b>.\n"
        "The free plan allows one channel — there is nothing to compare."
    ),

    # ── history ──────────────────────────────────────────────────────
    "history.title": "📈 <b>Stats history</b>",
    "history.pick_channel": "Pick a channel:",
    "history.limited": (
        "<i>{plan} plan: history for the last {days}d. "
        "PRO keeps {pro_days}d.</i>"
    ),
    "history.summary": (
        "📈 <b>{title}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Snapshots stored: <b>{snapshots}</b>\n"
        "Observed since: <b>{since}</b>\n"
        "{rows}\n"
        "{limit_note}"
    ),
    "history.row": "• {period}: {value}",
    "history.period_7": "7 days",
    "history.period_30": "30 days",
    "history.period_90": "90 days",
    "history.no_snapshots": (
        "No snapshots yet. The first one arrives within {interval} min "
        "of connecting the channel."
    ),

    # ── PRO ──────────────────────────────────────────────────────────
    "pro.title": "⭐ <b>PRO</b>",
    "pro.card": (
        "⭐ <b>SocialScore PRO</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Your plan: <b>{plan}</b>\n"
        "{expires_line}\n"
        "<b>Free</b>\n"
        "• 1 channel\n"
        "• basic statistics and rating\n"
        "• {free_days}d history\n\n"
        "<b>PRO</b>\n"
        "• up to {pro_channels} channels\n"
        "• {pro_days}d history\n"
        "• channel comparison\n"
        "• activity charts and full rating breakdown\n"
        "• report export\n"
        "• alerts on sharp changes"
    ),
    "pro.expires": "Valid until: <b>{date}</b>\n",
    "pro.no_expiry": "",
    "pro.buy": "⭐ Get PRO",
    "pro.payments_disabled": (
        "💳 Payments are switched off in this build.\n\n"
        "The payment architecture is in place: plans, subscriptions and "
        "access checks all work. To accept money, set "
        "<code>PAYMENTS_PROVIDER</code> in .env to "
        "<code>telegram_stars</code>, or to <code>provider_token</code> "
        "together with a <code>PAYMENTS_PROVIDER_TOKEN</code> from @BotFather.\n\n"
        "While payments are off the bot takes no money and promises no PRO."
    ),
    "pro.already": "PRO is already active on your account.",
    "pro.activated": (
        "✅ <b>PRO activated</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Valid until: <b>{date}</b>.\n"
        "Channel comparison, extended history and activity charts are unlocked."
    ),
    "pro.feature_locked": "This feature is part of PRO.",

    # ── settings ─────────────────────────────────────────────────────
    "settings.title": (
        "⚙️ <b>Settings</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Language: <b>{language}</b>\n"
        "Alerts: <b>{notifications}</b>\n"
        "Channels connected: <b>{channels}</b>"
    ),
    "settings.language": "🌐 Language: {value}",
    "settings.notifications_on": "🔔 Alerts: on",
    "settings.notifications_off": "🔕 Alerts: off",
    "settings.notifications_saved": "Alert preference saved.",
    "settings.language_saved": "Language switched to English.",
    "settings.data": "🗄 My data",
    "settings.data_card": (
        "🗄 <b>My data</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "What the bot stores:\n"
        "• your Telegram ID, name and username;\n"
        "• the list of connected channels;\n"
        "• statistics snapshots of those channels;\n"
        "• channel posts the bot saw as an administrator;\n"
        "• computed ratings.\n\n"
        "What the bot does <b>not</b> store or ask for:\n"
        "• passwords, login codes, 2FA;\n"
        "• your chats or private messages;\n"
        "• data about people who never contacted the bot.\n\n"
        "Delete everything with the button below."
    ),
    "settings.delete": "🗑 Delete my data",
    "settings.delete_confirm": (
        "Delete all your data permanently?\n"
        "Channels, snapshots and ratings will be erased."
    ),
    "settings.deleted": "Data deleted. Send /start to begin again.",

    # ── help ─────────────────────────────────────────────────────────
    "help.card": (
        "❓ <b>Help</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "<b>Connecting a channel</b>\n"
        "1. Add the bot as an administrator of the channel.\n"
        "2. Send the channel @username or forward any post.\n\n"
        "<b>Why there are no views</b>\n"
        "The Telegram Bot API does not expose post views — the field "
        "does not exist in the API. The numbers from the in-app "
        "“Statistics” screen come through MTProto on behalf of an "
        "administrator user, not a bot. See the button below.\n\n"
        "<b>Why statistics start from zero</b>\n"
        "The bot cannot read a channel's past: Telegram only delivers "
        "posts published after it became an administrator. Trends are "
        "built from snapshots the bot takes itself.\n\n"
        "<b>Commands</b>\n"
        "/start — menu\n"
        "/menu — menu\n"
        "/help — this page\n"
        "/privacy — what the bot stores"
    ),
    "help.limits": "📋 What the API exposes",
    "help.limits_card": (
        "📋 <b>Available metrics</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "{rows}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "<i>This list follows the official Telegram Bot API and "
        "changes together with it.</i>"
    ),
    "help.limits_row": "{icon} {name} — {source}",

    # ── metric names ─────────────────────────────────────────────────
    "cap.subscribers": "Subscribers",
    "cap.subscriber_growth": "Subscriber growth",
    "cap.posts": "Posts",
    "cap.reactions": "Reactions",
    "cap.views": "Views",
    "cap.avg_views": "Average views",
    "cap.forwards": "Forwards",
    "cap.boosts": "Boosts",
    "cap.identity": "Name and username",
    "cap.premium": "Premium",
    "cap.bio": "Profile bio",
    "cap.birthdate": "Birthday",
    "cap.appearance": "Profile appearance",
    "cap.gifts": "Gifts",
    "cap.telegram_rating": "Telegram rating",
    "cap.third_party_lookup": "Someone else's profile",
    "cap.audience": "Audience",
    "cap.growth": "Growth",
    "cap.engagement": "Engagement",
    "cap.consistency": "Consistency",
    "cap.presentation": "Presentation",

    # ── limitation notes ─────────────────────────────────────────────
    "note.growth_needs_history": (
        "Growth needs two snapshots. Only one has been taken — "
        "the second arrives in about {interval} min."
    ),
    "note.posts_since_connect": (
        "The bot counts posts from the moment it became an administrator. "
        "Telegram does not hand earlier publications to bots."
    ),
    "note.reactions_since_connect": (
        "Reaction counters reach an administrator bot through "
        "message_reaction_count updates — only for posts published "
        "after it was connected."
    ),
    "note.views_unavailable": (
        "The Telegram Bot API has no field for post views. This is not about "
        "the bot's rights: no such method exists in the API."
    ),
    "note.forwards_unavailable": (
        "Bot API does not return a forward counter for a post."
    ),
    "note.boosts_partial": (
        "Bot API exposes the channel's boost threshold and a given user's "
        "boosts, but not the total boost count."
    ),
    "note.subscribers_unknown": (
        "Engagement cannot be computed without the subscriber count."
    ),
    "note.growth_zero_baseline": (
        "The first snapshot had 0 subscribers — a growth percentage is undefined."
    ),
    "note.birthdate_optional": (
        "A birthday shows only if the user set it and made it visible."
    ),
    "note.gifts_public_only": (
        "Only gifts displayed on the profile are visible. "
        "Hidden gifts are not exposed by Bot API."
    ),
    "note.telegram_rating_official": (
        "ChatFullInfo.rating is Telegram's own metric based on Stars spending. "
        "SocialScore is computed separately and is not equivalent to it."
    ),
    "note.third_party_unavailable": (
        "Bot API cannot return the profile of someone who never contacted the "
        "bot. Bots have no people search by @username."
    ),
    "note.instagram_next_stage": (
        "Instagram arrives in the next stage through the official "
        "Instagram Graph API. No authorisation workarounds are used."
    ),

    # ── legal alternatives ───────────────────────────────────────────
    "alt.views": (
        "<b>How to get views legitimately</b>\n"
        "These numbers come from the MTProto method stats.getBroadcastStats — "
        "the same source as the in-app “Statistics” screen. It needs a "
        "separate TDLib service authorised as an administrator user "
        "of the channel:\n"
        "1. get api_id and api_hash at my.telegram.org;\n"
        "2. run a TDLib service as a channel administrator;\n"
        "3. call getChatStatistics and feed the series into SocialScore.\n\n"
        "The contract for this already exists at "
        "<code>integrations/telegram/tdlib_provider.py</code>.\n\n"
        "The bot does not and will not ask for passwords or login codes."
    ),
    "alt.forwards": (
        "The forward counter comes from the same source as views: channel "
        "statistics over MTProto. It is not reachable through a bot."
    ),
    "alt.third_party": (
        "Legitimate options:\n"
        "• ask the person to send /start to the bot;\n"
        "• forward their message into this chat — if they have not hidden "
        "the link to their account."
    ),

    # ── errors ───────────────────────────────────────────────────────
    "error.chat_not_found": (
        "Channel not found. Check the @username or forward a post from it."
    ),
    "error.bot_not_in_chat": (
        "The bot is not in this channel. Add it as an administrator and retry."
    ),
    "error.not_admin": (
        "The bot is in the channel but not an administrator (status: {status}).\n"
        "Without admin rights Telegram delivers neither posts nor reactions."
    ),
    "error.private_invite_link": (
        "Bot API cannot resolve invite links (t.me/+…).\n"
        "Forward any post from the channel instead — that is enough."
    ),
    "error.not_a_channel": (
        "This is not a channel but a {kind}. Only channels are supported for now."
    ),
    "error.api_error": "Telegram API is not responding right now. Try again later.",
    "error.forward_no_user": (
        "The forwarded message carries no information about its author."
    ),
}
