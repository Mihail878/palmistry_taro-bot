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
        "\n"
        "{name}, pick a section.\n"
        "{plan} plan · {channels} channels"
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
        "\n"
        "Hello, {name}.\n"
        "\n"
        "The bot tracks your channels and how they change, reads your profile — styling, gifts, Premium — and folds it all into a SocialScore from 0 to 1000. Channels can be compared with each other.\n"
        "\n"
        "Every number comes from the official Telegram Bot API. When the API has no such metric, the bot says so instead of drawing a plausible figure."
    ),
    "start.added": "Profile created. Welcome.",

    # ── channels ─────────────────────────────────────────────────────
    "channels.title": "📊 <b>Channel analytics</b>",
    "channels.empty": (
        "<b>Channel analytics</b>\n"
        "\n"
        "No channels connected yet.\n"
        "Add the bot as an administrator of your channel so it can see the numbers."
    ),
    "channels.list": "<b>Your channels</b>",
    "channels.add": "➕ Connect a channel",
    "channels.add_prompt": (
        "<b>Connecting a channel</b>\n"
        "\n"
        "Add {bot} to the channel as an administrator. The status itself is what matters: without it Telegram sends the bot neither posts nor reaction counters. Any single right is enough — usually “Post messages”.\n"
        "\n"
        "Then send the channel @username or a t.me link here, or just forward any post.\n"
        "\n"
        "<i>A private channel without a @username can only be connected by forwarding a post: the Bot API does not resolve invite links.</i>"
    ),
    "channels.checking": "⏳ Checking access and rights…",
    "channels.already": "This channel is already connected.",
    "channels.limit": (
        "The <b>{plan}</b> plan allows <b>{limit}</b> channel(s).\n"
        "Disconnect one or upgrade to PRO."
    ),
    "channels.growth_pending": "Growth appears after the second snapshot, in about {interval} min.",
    "channels.quality_line": "{percent}% of metrics measured, ceiling {max} for now",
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
    "channels.top_posts_title": "<b>Top posts by reactions</b>",
    "channels.post_line": (
        "{index}. {date} · {reactions}\n"
        "<i>{preview}</i>"
    ),
    "channels.not_enough_for_chart": (
        "A chart needs at least 2 snapshots.\n"
        "Right now there are <b>{points}</b>. Next snapshot in about {interval} min."
    ),

    # ── profile ──────────────────────────────────────────────────────
    "profile.title": "👤 <b>Profile analysis</b>",
    "profile.intro": (
        "<b>Profile analysis</b>\n"
        "\n"
        "The bot reads profiles through the official Bot API.\n"
        "\n"
        "It can analyse <b>your own profile</b> — you have already written to the bot — and <b>the author of a forwarded message</b>, unless they hid the link to their account in privacy settings.\n"
        "\n"
        "An arbitrary profile by @username is not available: the Bot API does not return data about people who never contacted the bot. That is a platform limit."
    ),
    "profile.analyze_me": "🔍 Analyse my profile",
    "profile.forward_hint": "📩 Or forward a message from the person here.",
    "profile.gifts_none": "No gifts on the profile, or they are hidden by settings.",
    "profile.gifts_rarest": "Rarest — <b>{name}</b>, {rarity} per 1000",
    "profile.forwarded_hidden": (
        "The author of this message hides the link to their account in "
        "privacy settings. The profile cannot be analysed — that is "
        "privacy working correctly, not an error."
    ),
    "profile.forwarded_from_channel": (
        "This is a forwarded channel post, not a personal message.\n"
        "Channels live in “📊 Channel analytics”."
    ),

    # ── rating ───────────────────────────────────────────────────────
    "rating.title": "🏆 <b>My rating</b>",
    "rating.intro": (
        "<b>SocialScore</b>\n"
        "\n"
        "A 0–1000 score built from the metrics that could actually be measured.\n"
        "\n"
        "<b>Tiers</b>\n"
        "🌱 Beginner 0–199   🔹 Amateur 200–399\n"
        "🔷 Advanced 400–599   💠 Pro 600–799\n"
        "👑 Elite 800–949   🏆 Legend 950–1000\n"
        "\n"
        "<i>This is SocialScore's own estimate, not an official Telegram rating.</i>"
    ),
    "rating.my_profile": "👤 Profile rating",
    "rating.my_channels": "📊 Channel ratings",
    "rating.breakdown_title": "<b>How {score} adds up</b>",
    "rating.preliminary": (
        "<i>Preliminary: {percent}% of metrics measured. The longer the bot watches the channel, the more accurate it gets.</i>"
    ),
    "rating.explain": "📐 How it is calculated",
    "rating.no_subject": "Nothing to score yet: connect a channel or analyse your profile.",

    # ── comparison ───────────────────────────────────────────────────
    "compare.title": "⚖️ <b>Compare channels</b>",
    "compare.need_two": (
        "<b>Channel comparison</b>\n"
        "\n"
        "At least two connected channels are needed; you have {count}."
    ),
    "compare.pick_first": "Pick the first channel:",
    "compare.pick_second": "Now the second channel:",
    "compare.same_channel": "Pick two different channels.",
    "compare.verdict_left": "<b>{name}</b> leads",
    "compare.verdict_right": "<b>{name}</b> leads",
    "compare.chart_title": "Comparison: % of the leader per metric",
    "compare.verdict_tie": "A tie on SocialScore.",
    "compare.pro_only": (
        "Channel comparison is part of <b>PRO</b>.\n"
        "The free plan allows one channel — there is nothing to compare it with."
    ),

    # ── history ──────────────────────────────────────────────────────
    "history.title": "📈 <b>Stats history</b>",
    "history.pick_channel": "Pick a channel:",
    "history.limited": "<i>{plan} plan: {days} days of history. PRO keeps {pro_days}.</i>",
    "history.summary": (
        "<b>{title}</b>\n"
        "{snapshots} · watching since {since}\n"
        "\n"
        "{rows}\n"
        "{limit_note}"
    ),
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
        "<b>SocialScore PRO</b>\n"
        "\n"
        "Your plan: <b>{plan}</b>\n"
        "{expires_line}\n"
        "<b>Free</b>\n"
        "One channel, basic statistics and rating, {free_days} days of history.\n"
        "\n"
        "<b>PRO</b>\n"
        "Up to {pro_channels} channels, {pro_days} days of history.\n"
        "Channel comparison and the posting-activity chart.\n"
        "CSV report export.\n"
        "Alerts when subscribers or the rating tier move sharply."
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
        "<b>PRO activated</b>\n"
        "\n"
        "Valid until {date}.\n"
        "Channel comparison, long history, the activity chart, CSV export and alerts are unlocked."
    ),
    "pro.feature_locked": "This feature is part of PRO.",

    # ── settings ─────────────────────────────────────────────────────
    "settings.title": (
        "<b>Settings</b>\n"
        "\n"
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
        "The bot stores your Telegram ID, name and username, the list of connected channels, their statistics snapshots, the posts it saw as an administrator, and the ratings it computed.\n"
        "\n"
        "The bot does <b>not</b> store or ask for passwords, login codes or 2FA, does not read your chats, and collects nothing about people who never contacted it.\n"
        "\n"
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
        "<b>Help</b>\n"
        "\n"
        "<b>Connecting a channel</b>\n"
        "Add the bot as an administrator of the channel, then send its @username here or forward any post.\n"
        "\n"
        "<b>Why there are no views</b>\n"
        "The Bot API has no field for post views. The numbers on the in-app “Statistics” screen come through MTProto on behalf of an administrator user, not a bot. See the button below.\n"
        "\n"
        "<b>Why statistics start from zero</b>\n"
        "A channel's past is out of reach: Telegram only delivers posts published after the bot became an administrator. Trends are built from snapshots the bot takes itself.\n"
        "\n"
        "<b>Commands</b>\n"
        "/start and /menu — menu\n"
        "/help — this page\n"
        "/privacy — what is stored"
    ),
    "help.limits": "📋 What the API exposes",
    "help.limits_card": (
        "<b>Available metrics</b>\n"
        "\n"
        "{rows}\n"
        "\n"
        "<i>This list follows the official Telegram Bot API and changes together with it.</i>"
    ),
    "help.limits_row": "{icon} {name} — {source}",
    "help.section_channel": "📊 <b>Channel</b>",
    "help.section_profile": "👤 <b>Profile</b>",

    # ── alerts ─────────────────────────────────────────────────
    "alert.growth_spike": (
        "📈 <b>{title}</b>\n"
        "+{delta} subscribers in a day ({percent}). Now {subscribers}."
    ),
    "alert.growth_drop": (
        "📉 <b>{title}</b>\n"
        "{delta} subscribers in a day ({percent}). Now {subscribers}."
    ),
    "alert.rating_up": (
        "🏆 <b>{title}</b>\n"
        "SocialScore rose to {score} — {tier} tier (was {was})."
    ),
    "alert.rating_down": (
        "🔻 <b>{title}</b>\n"
        "SocialScore fell to {score} — {tier} tier (was {was})."
    ),
    "alert.subscription_expiring": (
        "⭐ PRO ends in {days} days.\n"
        "Free limits apply after that; your data stays."
    ),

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
    "cap.rating": "SocialScore",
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

    # ── plural forms ─────────────────────────────────────────────
    "plural.subscribers": "subscriber|subscribers|subscribers",
    "plural.posts": "post|posts|posts",
    "plural.reactions": "reaction|reactions|reactions",
    "plural.days": "day|days|days",
    "plural.snapshots": "snapshot|snapshots|snapshots",
    "plural.channels": "channel|channels|channels",
    "plural.gifts": "gift|gifts|gifts",
    "channels.observed_since": "watching since {date}",
    "channels.growth_for": "{value} in {period}",
    "channels.per_post": "{value} per post",
    "channels.engagement_label": "engagement {value}",
    "channels.reactions_pending": "Reactions start counting from the first new post.",
    "channels.no_views_line": "The Bot API exposes no views and no forwards.",
    "channels.score_line": "{score} of 1000 · {tier}",
    "channels.connected": (
        "<b>{title}</b> is connected.\n"
        "\n"
        "Currently {subscribers}.\n"
        "Snapshots run every {interval} min; growth shows up after the second one."
    ),
    "rating.missing_hint": "A dash means there is nothing to measure yet.",
    "compare.side_left": "A — {name}",
    "compare.side_right": "B — {name}",
    "compare.col_left": "A",
    "compare.col_right": "B",
    "compare.absent_hint": "A dash means neither side has the data.",
    "profile.line_bio": "Bio: {value}",
    "profile.line_birthdate": "Birthday: {value}",
    "profile.line_appearance_rich": "Profile styled: {count} of {total}",
    "profile.line_appearance_plain": "Default profile styling",
    "profile.line_personal_channel": "has a personal channel",
    "profile.line_no_photo": "no profile photo",
    "profile.gifts_collectible": "{value} collectible",
    "profile.gifts_stars": "regular ones worth about {stars} ⭐",
    "profile.telegram_rating": "Telegram rating: <b>{rating}</b>, level {level}",
    "profile.telegram_rating_note": "<i>This is Telegram's own Stars-spending metric, not our estimate.</i>",
    "profile.premium_unknown": "Premium: {value}",
    "history.locked_cell": "PRO only",
    "channels.export": "⬇️ Export CSV",
    "channels.export_caption": (
        "<b>{title}</b> — {rows} rows for the last {days} days.\n"
        "The file opens in Excel and Google Sheets."
    ),
    "channels.export_empty": (
        "Nothing to export yet: no snapshots and no posts.\n"
        "The first snapshot arrives in about {interval} min."
    ),
    "export.col_date": "date",
    "export.col_subscribers": "subscribers",
    "export.col_change": "daily change",
    "export.col_posts": "posts",
    "export.col_reactions": "reactions",
    "admin.title": "🛠 <b>Service summary</b>",
    "admin.users": "Users",
    "admin.active_24h": "Active in 24h",
    "admin.blocked": "Blocked the bot",
    "admin.channels": "Channels connected",
    "admin.channels_active": "Of them active",
    "admin.snapshots": "Statistics snapshots",
    "admin.snapshots_24h": "Snapshots in 24h",
    "admin.posts": "Posts tracked",
    "admin.pro": "Active PRO",
    "admin.alerts_24h": "Alerts in 24h",
    "admin.since": "Observations run since {date}.",
    "admin.privacy": (
        "Counters only. The bot never shows the owner anyone's name, "
        "post text or channel link."
    ),
    "compare.log": "🕘 Past comparisons",
    "compare.log_title": "🕘 <b>Past comparisons</b>",
    "compare.log_empty": "Nothing compared yet. Pick two channels and the result will be kept here.",
    "compare.log_hint": "Any comparison can be repeated: the numbers are recalculated for today.",
    "compare.log_gone": "<i>A channel was disconnected, cannot repeat.</i>",
    "compare.col_when": "when",
    "compare.col_pair": "pair",
    "compare.col_winner": "ahead",
    "compare.repeat": "↻ {left} / {right}",
    "compare.draw": "draw",
    "channels.latest_posts_title": "<b>Latest posts</b>",
    "channels.latest_posts_note": "No reactions yet, so these are simply the latest posts. Once the channel gets reactions, this becomes the top by reactions.",
    "settings.data_title": "🗄 <b>My data</b>",
    "data.channels": "Channels connected",
    "data.snapshots": "Statistics snapshots",
    "data.posts": "Posts stored",
    "data.ratings": "Rating calculations",
    "data.comparisons": "Comparisons",
    "data.notifications": "Alerts sent",
    "data.since": "Records kept since {date}.",
}
