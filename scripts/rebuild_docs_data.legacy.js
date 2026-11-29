// Normalize and enrich docs-data.js while preserving feature-specific command references.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..');
const dataPath = path.join(root, 'docs-data.js');
const source = fs.readFileSync(dataPath, 'utf8');
const context = {};
vm.createContext(context);
vm.runInContext(`${source}\n;globalThis.__docs = docsData;`, context);

const original = context.__docs;
const removedIds = new Set(['automod_filters', 'welcome_farewell', 'polls']);
const seen = new Set();
const docs = original.filter((doc) => {
    if (removedIds.has(doc.id) || seen.has(doc.id)) return false;
    seen.add(doc.id);
    return true;
});

function replaceDoc(id, replacement) {
    const index = docs.findIndex((doc) => doc.id === id);
    if (index >= 0) docs[index] = replacement;
    else docs.push(replacement);
}

function addBefore(id, beforeId, doc) {
    if (docs.some((item) => item.id === id)) return;
    const index = docs.findIndex((item) => item.id === beforeId);
    docs.splice(index >= 0 ? index : docs.length, 0, doc);
}

// Add a prose section to an existing guide, just above its Commands Reference.
function insertSection(id, title, paragraphs) {
    const doc = docs.find((item) => item.id === id);
    if (!doc || doc.content.some((item) => item.type === 'heading' && item.text === title)) return;
    const insertion = [{ type: 'heading', text: title }];
    for (const paragraph of paragraphs) insertion.push({ type: 'text', text: paragraph });
    const commandIndex = doc.content.findIndex((item) => item.type === 'commands');
    doc.content.splice(commandIndex >= 0 ? commandIndex : doc.content.length, 0, ...insertion);
}

function insertSetup(id, title, items, text = '') {
    const doc = docs.find((item) => item.id === id);
    if (!doc || doc.content.some((item) => item.type === 'heading' && item.text === title)) return;
    const insertion = [{ type: 'heading', text: title }];
    if (text) insertion.push({ type: 'text', text });
    insertion.push({ type: 'list', items });
    const commandIndex = doc.content.findIndex((item) => item.type === 'commands');
    doc.content.splice(commandIndex >= 0 ? commandIndex : doc.content.length, 0, ...insertion);
}

// Extend a guide's own Commands Reference. A command already listed is left
// alone, so a rebuild stays idempotent and an edit here cannot duplicate a row.
function addCommands(id, items) {
    const doc = docs.find((item) => item.id === id);
    if (!doc) return;
    const block = doc.content.find((item) => item.type === 'commands');
    if (!block) return;
    const listed = new Set(block.items.map((item) => item.cmd));
    for (const item of items) {
        if (!listed.has(item.cmd)) block.items.push(item);
    }
}

replaceDoc('quickstart', {
    id: 'quickstart',
    icon: 'ph-rocket-launch',
    title: 'Install and set up',
    subtitle: 'Invite it, move its role to the top, choose your switches, turn logging on, then test in a private channel. Do these in order and nothing bites you later.',
    content: [
        { type: 'heading', text: 'Before you invite it' },
        { type: 'list', items: [
            'Sign in with a Discord account that has Manage Server. Use the owner or an Administrator account for the first setup.',
            'Make a private staff channel for testing commands, and a private log channel such as #seanbot-logs.',
            'Write down which of your existing roles are administrators, moderators, support staff, event staff, and ordinary members.',
            'Keep the role hierarchy in mind: SeanBot can only manage members and roles below its highest role.'
        ] },
        { type: 'heading', text: '1. Invite it and move its role up' },
        { type: 'list', items: [
            'Invite SeanBot from this site and pick the server you want to configure.',
            'Open Server Settings > Roles and drag the SeanBot role above every role it has to assign, remove, quarantine, mute, or manage.',
            'Leave View Channel, Send Messages, Embed Links, Attach Files, Read Message History, and Use Application Commands alone in the channels where it is meant to work.',
            'Add feature-specific permissions only where a feature needs them. Create Expressions is required for approved emoji suggestions, and Manage Roles for role automation.'
        ] },
        { type: 'heading', text: '2. Check it landed' },
        { type: 'commands', title: 'First Checks', items: [
            { cmd: '/dashboard', desc: 'Open your server dashboard.' },
            { cmd: '/serverinfo', desc: 'Confirm SeanBot can read the server and member information.' },
            { cmd: '/staff diagnose', desc: 'Check role hierarchy, channel access, and important bot permissions.' },
            { cmd: '/serveradmin modules', desc: 'See which feature modules are enabled for this server.' }
        ] },
        { type: 'text', text: 'SeanBot tries to DM the inviter, or the server owner if the inviter cannot be identified. Set up SeanBot suggests features for your server type, Quick guide explains the bot, and Open dashboard appears if a sign-in link was created. If the DM fails, SeanBot tries a writable channel. You can also run /setup in the server.' },
        { type: 'text', text: 'Most modules start on; Last Message tracking, Staff List and Verification are opt-in. The wizard enables selected features but does not turn others off. Setup ends with an access check; run /permissions for more detail.' },
        { type: 'heading', text: '3. Sign in and hand out access' },
        { type: 'list', items: [
            'Sign in with Discord, choose your server, and open Module Settings.',
            'A server that has never saved a module choice shows a getting-started card pointing at Module Settings. Most modules start on; Last Message tracking, Staff List and Verification start off.',
            'Open Server Access before you let other staff into the dashboard. Give each trusted role the pages and the single actions it needs, and no more than that.',
            'Use Dashboard Logs to see who changed settings, deleted records, approved requests, or acted in the dashboard.'
        ] },
        { type: 'heading', text: '4. Set logging up first' },
        { type: 'list', items: [
            'Open Log Config: logging is on already, and it needs a channel to report into.',
            'Choose All logs in one channel for the fastest start, or Separate channels when moderation, security, member, voice, and staff logs have to be kept apart.',
            'Review the events you want logged: moderation, security, staff workflows, public reports, ban appeals, emoji suggestions, tickets, and dashboard actions.',
            'Changes to the logging settings are always recorded, including the change that turns logging off, so nobody can alter the configuration without leaving a trace.',
            'Make one harmless dashboard change and run one test command, then check both landed in the log channel you expected.'
        ] },
        { type: 'heading', text: '5. Tune security once you can watch it' },
        { type: 'list', items: [
            'Anti-Raid is on from the start, so open its dashboard page rather than switching it on.',
            'Choose your trusted staff roles, safe domains, alert channels, and a quarantine role placed below SeanBot.',
            'Start in Canary mode, where detections are logged without punishing anyone.',
            'Run /antiraid audit and /antiraid simulate, read the output, and turn enforcement on only once your trusted roles and thresholds are right.'
        ] },
        { type: 'heading', text: '6. Set up your staff workflows' },
        { type: 'list', items: [
            'Confirm moderator roles have only the Discord permissions they need, and sit below the server owner.',
            'Configure warnings and moderation presets before your staff start issuing cases.',
            'Create the private review channels for ban appeals, public reports, community suggestions, emoji suggestions, tickets, and leave requests before you enable those modules.',
            'Assign reviewer or support roles on each feature page, then submit one test request from a non-staff account.'
        ] },
        { type: 'heading', text: '7. Add the extras you want' },
        { type: 'list', items: [
            'Events and time: Timezones, TimePing, Calendar, Event Countdowns, Raid Polls, and Reminders.',
            'Engagement: Starboard, AutoPin, Reaction Pings, Sticky Messages, Polls, Team-Ups, and Returning Roles.',
            'Server tools: Temporary Voice Channels, Server Counters, Activity Tracking, Voice Analytics, Emoji Analytics, and Last Message tracking.',
            'Content tools: Embed Builder, Emoji Manager, reactions, aliases, translation, and custom replies.',
            'Cross-server tools: Federation thread networks, regular channel relays, identities, and federated Team-Ups.',
            'Wizard101 tools: damage, items, decks, Beastmoon, pets, spell lookup, strategies, raid recap, tapestries, and Team-Ups.'
        ] },
        { type: 'heading', text: '8. Run the final check' },
        { type: 'list', items: [
            'Run /staff diagnose again now that everything is configured.',
            'Test one member command, one moderator command, one dashboard change, one approval workflow, and one scheduled or automated feature.',
            'Confirm the bot cannot manage roles above its own role, and that ordinary members cannot reach staff-only dashboard actions.',
            'Check that the logs name the actor, the action, the target, and the result in plain language.',
            'Review Module Settings and disable anything you are not using.'
        ] },
        { type: 'callout', variant: 'note', title: 'If a command does not appear', text: 'Check three things, in this order: the module is switched off, the command is disallowed under Server Settings > Integrations, and the user has the role or Discord permission it needs. SeanBot also has to be able to view the channel you are typing in. Discord can take a short while to show newly synced commands.' }
    ]
});

replaceDoc('core', {
    id: 'core',
    icon: 'ph-layout',
    title: 'Dashboard, Modules & Staff Access',
    subtitle: 'What the switches and the dashboard permissions actually do, and what to check when a command is missing.',
    content: [
        { type: 'heading', text: 'Module Settings' },
        { type: 'text', text: 'The switches are per server. Most modules start on; Last Message tracking, Staff List and Verification start off. Turning one off hides its dashboard page and blocks its protected actions without deleting its saved settings.' },
        { type: 'list', items: [
            'Skim Module Settings once before you configure a feature, and switch off what this server does not want.',
            'Use search and Enabled Only to review what is actually running.',
            'After disabling a scheduled feature, check its guide for any messages, channels, or roles that should be removed manually.'
        ] },
        { type: 'heading', text: 'Server Access' },
        { type: 'text', text: 'Server Access hands dashboard pages and single actions to Discord roles. You can give a role read-only access to a page without also handing it approval, deletion, or configuration.' },
        { type: 'list', items: [
            'Keep full administrator access limited to server administrators.',
            'Give support roles only ticket actions, reviewers only their queue actions, and event staff only event or scheduling controls.',
            'Test delegated access with a non-administrator account before relying on it.',
            'Review Dashboard Logs regularly and remove access when a staff role changes purpose.'
        ] },
        { type: 'commands', title: 'Related Commands', items: [
            { cmd: '/dashboard', desc: 'Open the dashboard for the current server.' },
            { cmd: '/serveradmin modules', desc: 'List the server module states.' },
            { cmd: '/serveradmin module [module] [enabled]', desc: 'Enable or disable one module from Discord.' },
            { cmd: '/prefix [new_prefix]', desc: 'View or change the optional legacy text-command prefix.' },
            { cmd: '/staff diagnose', desc: 'Check common permission, channel, and hierarchy problems.' }
        ] }
    ]
});

addBefore('server_admin', 'antiraid', {
    id: 'server_admin',
    icon: 'ph-wrench',
    title: 'Server Administration Helpers',
    subtitle: 'Modules, roles, channels and bot messages, handled from inside Discord.',
    content: [
        { type: 'heading', text: 'Before you use these' },
        { type: 'list', items: [
            'Put SeanBot above every role it has to create, edit, delete, add, or remove.',
            'The person running a role command must also be allowed to manage the target role.',
            'Use Dashboard Logs and server logs to retain an audit trail for dashboard and Discord changes.',
            'The say command suppresses mass mentions, but staff should still use it only in approved channels.'
        ] },
        { type: 'commands', title: 'Commands', items: [
            { cmd: '/serveradmin modules', desc: 'List all optional module states.' },
            { cmd: '/serveradmin module [module] [enabled]', desc: 'Enable or disable a module.' },
            { cmd: '/serveradmin addrole [name] [color]', desc: 'Create a role below SeanBot.' },
            { cmd: '/serveradmin editrole [role]', desc: 'Change a role name, color, display, or mentionable state.' },
            { cmd: '/serveradmin delrole [role]', desc: 'Delete a manageable role.' },
            { cmd: '/serveradmin memberrole [member] [role] [action]', desc: 'Add, remove, or toggle a member role.' },
            { cmd: '/serveradmin editchannel [channel]', desc: 'Edit a text channel name, topic, NSFW state, or slowmode.' },
            { cmd: '/serveradmin mods', desc: 'List roles that currently have moderation permissions.' },
            { cmd: '/serveradmin say [message]', desc: 'Send a plain message through SeanBot.' }
        ] }
    ]
});

replaceDoc('verification', {
    id: 'verification',
    icon: 'ph-seal-check',
    title: 'Verification Gate',
    subtitle: 'Hold new members until they prove they are real, by button, question or picture code, with an optional staff review queue.',
    content: [
        { type: 'heading', text: 'What It Does' },
        { type: 'text', text: 'Verification holds new members back from the roles you choose until they pass a check. You choose one of three methods, the roles that unlock the server, and how many tries somebody gets. Nothing is held until you turn the gate on: the module is off by default, so a server that never configures it is unaffected.' },
        { type: 'callout', variant: 'tip', title: 'Off until you ask for it', text: 'The module ships switched off. Turn it on from the dashboard Verification page, or with /verification setup, and members who join after that are gated. People who were already in the server are never sent back through it.' },
        { type: 'heading', text: 'The Three Methods' },
        { type: 'list', items: [
            'Button: one click on the prompt and the member is verified. This is the default, and the quickest option for a server that only wants proof of a pulse.',
            'Question: the member answers a question you set. Answers are matched ignoring case and extra spaces, and you can accept several spellings separated by a pipe character.',
            'Picture code: the bot shows an image with a five-character code and the member types it. Codes skip the characters people confuse, such as 0 and O or 1 and I, so a real person can read them.'
        ] },
        { type: 'heading', text: 'Account Checks' },
        { type: 'text', text: 'Two rules can run before the member ever sees a prompt. A minimum account age turns away freshly created accounts, and Require a profile picture turns away accounts with no picture. An account that fails either check is kicked on join instead of being invited to verify, so the prompt stays for people who have a chance of passing.' },
        { type: 'list', items: [
            'Minimum account age runs from 0 to 365 days. Zero means no age check.',
            'Both checks are off by default. A server with no gift-account problem does not need them.',
            'These checks apply whether or not the staff review queue is on.'
        ] },
        { type: 'heading', text: 'Roles and Attempts' },
        { type: 'list', items: [
            'Up to ten roles can be granted on verification. They must be normal roles below SeanBot in the role list, not managed by an integration, and not the default role.',
            'Attempts run from one to ten, with three as the default, and apply to the question and picture methods: a wrong answer or code spends one. A member who uses them all is locked out until staff step in.',
            'The kick timer is off unless you set it. When it is set, anybody who has not passed within that many minutes is kicked, including somebody waiting in the staff review queue; the bot checks every five minutes, so the kick lands shortly after the deadline.',
            'A member who was kicked or is locked out can be verified by hand with /verification member. Somebody still waiting in the queue can be approved from the dashboard or the card instead.'
        ] },
        { type: 'heading', text: 'Setting It Up' },
        { type: 'text', text: 'The dashboard Verification page holds every setting in one form: the prompt channel, the method, the roles, the account rules, the attempt limit, the kick timer, the question and the review queue. Pick the channel first, because that is where the prompt is posted, then save and tick Enable Verification. The gate itself can also be set up from Discord with the commands below; the review queue and its log channel are dashboard-only.' },
        { type: 'list', items: [
            'Create a channel such as #verify that new members can see and the bot can post in. The bot posts one prompt there for each member who joins.',
            'Give the roles you want to grant a position below the SeanBot role, or the bot cannot add them.',
            'Run /verification setup with the channel and method, then /verification role add once per role.',
            'Run /verification question before you rely on the question method, or members are told no question is set.',
            'Test with an account that is not staff, and confirm the roles arrive only after the check passes.'
        ] },
        { type: 'heading', text: 'The Staff Review Queue' },
        { type: 'text', text: 'When you want a person to make the call, turn on Send new members to review on the dashboard and pick a review queue channel, plus a log channel if you want an audit trail. New members who pass the account checks are then posted to the queue instead of being prompted, and staff decide with four buttons: Approve, Deny, Kick and Ban. Approve grants the verification roles, Deny closes the entry and leaves the member in the server without those roles, and Kick and Ban remove them.' },
        { type: 'list', items: [
            'Every decision is posted to the log channel, if you set one, with the member, the staff member, the method and the reason. The card in the queue is replaced with the decision and the reason too, so nobody has to guess what happened to it.',
            'The same four buttons are on the Discord card and on the dashboard Verification page, under Pending reviews, so staff do not have to be in Discord to work the queue.',
            'The queue lists the longest wait first, up to fifty entries, with the join date and account creation date beside each name.',
            'A member who leaves while waiting is marked as gone. Ban still works by user ID if they are already gone.',
            'If the queue channel is missing or unset, the bot falls back to the normal prompt rather than leaving somebody stuck with no instructions.',
            'In Server Access, Verification has two grants: settings for the gate itself and review for the queue. A moderator can work the queue without being able to change the rules.',
            'On Discord the queue card checks Discord permissions instead: its buttons need Manage Server or Ban Members there, regardless of what the dashboard grants.'
        ] },
        { type: 'heading', text: 'Reasons on Deny, Kick and Ban' },
        { type: 'text', text: 'Those three buttons ask for a reason, because the reason is what makes the log useful a month later. On Discord the button opens a short form that will not submit empty; on the dashboard every queue row has a reason field beside the buttons. The bot refuses a deny, kick or ban with no reason and says so on the page or in the reply. Approve never asks, since there is nothing to explain about letting somebody in.' },
        { type: 'callout', variant: 'note', title: 'Deny is not a kick', text: 'Deny keeps the member in the server without the verification roles and closes their entry. Pressing Verify again tells them staff have closed it, so the prompt does not let them back in. If you meant to remove them, use Kick or Ban. If you denied somebody by mistake, verify them by hand with /verification member.' },
        { type: 'heading', text: 'When Somebody Is Stuck' },
        { type: 'list', items: [
            'Have them run /verify to get the button again, or verify them by hand with /verification member.',
            'Check the prompt channel: if the bot cannot post there, no prompt is sent and the member has nothing to click.',
            'Run /verification status to see the method, channel, roles and rules the bot is actually using.',
            'If the method is Picture code and the member cannot read the image, verify them by hand rather than raising the attempt limit.',
            'Turn the gate off with /verification disable, or the Enable Verification switch in the dashboard, when the queue of new members is not worth the delay.'
        ] },
        { type: 'commands', title: 'Commands Reference', items: [
            { cmd: '/verification setup [channel] [method]', desc: 'Turn the gate on, post prompts in that channel, and choose button, question or picture code.' },
            { cmd: '/verification rules [min_age_days] [require_avatar] [attempts] [kick_minutes]', desc: 'Set the account age floor, the avatar check, the attempt limit and the kick timer.' },
            { cmd: '/verification question [question] [answers]', desc: 'Set the question and the accepted answers, separated by a pipe character.' },
            { cmd: '/verification role add [role]', desc: 'Grant one more role when a member passes.' },
            { cmd: '/verification role remove [role]', desc: 'Stop granting a role on verification.' },
            { cmd: '/verification role list', desc: 'List the roles currently granted on verification.' },
            { cmd: '/verification member [member]', desc: 'Verify one member by hand, skipping the prompt.' },
            { cmd: '/verification status', desc: 'Show the settings the bot is using, including the review queue and log channels.' },
            { cmd: '/verification disable', desc: 'Turn the gate off without deleting its settings.' },
            { cmd: '/verify', desc: 'Get the verify button again, privately, for yourself.' }
        ] }
    ]
});

addBefore('recap_tracker', 'pet_tome', {
    id: 'recap_tracker',
    icon: 'ph-notebook',
    title: 'W101 Raid & Activity Recap',
    subtitle: 'Log a raid after the fact: win or loss, keys used, who hosted, who swapped schools, and who saw the wipe happen.',
    content: [
        { type: 'heading', text: 'Setup' },
        { type: 'list', items: [
            'Choose the roster or recap channel with /w101 set_roster_channel.',
            'Confirm event staff can use the W101 tracking commands in that channel.',
            'Record a test result and verify it appears in the intended recap or analytics view.',
            'Use /w101 remove_roster_channel before deleting or replacing the configured channel.'
        ] },
        { type: 'commands', title: 'Tracking Commands', items: [
            { cmd: '/w101 win', desc: 'Record a win.' },
            { cmd: '/w101 loss', desc: 'Record a loss.' },
            { cmd: '/w101 key_hosted', desc: 'Record a hosted key.' },
            { cmd: '/w101 raid_hosted', desc: 'Record a hosted raid.' },
            { cmd: '/w101 school_swap', desc: 'Record a school swap.' },
            { cmd: '/w101 wipe_witnessed', desc: 'Record a witnessed wipe.' }
        ] }
    ]
});

addBefore('events', 'raids', {
    id: 'events',
    icon: 'ph-hourglass-medium',
    title: 'Live Event Countdowns & Polls',
    subtitle: 'Countdown channels for game updates, tournaments, raid nights and server events. They rename themselves as the clock runs down.',
    content: [
        { type: 'heading', text: 'What It Does' },
        { type: 'text', text: 'SeanBot creates a voice channel whose name is the countdown, then renames it as the clock runs down, so members can see the time left without opening anything. The channel is removed about an hour after the event ends. The same system runs polls and raid sign-ups, with a fill bar showing how many spots are taken.' },
        { type: 'heading', text: 'Creating One' },
        { type: 'list', items: [
            'Run /create. It asks whether you are making a countdown timer, a poll, or a raid sign-up.',
            'Give it a short name. The name appears in the countdown channel, so keep it under 25 characters.',
            'Set the time. For events, also set the duration in minutes; the default is 60.',
            'For raid sign-ups, set the raid size to show how many spots there are. Leave it empty for a plain countdown.',
            'Optionally pick a standard emoji to show in the channel name, such as a calendar or a trophy.',
            'Already have a post describing the event? Run /create with that message link and the name and time are filled in for you.'
        ] },
        { type: 'heading', text: 'While It Is Running' },
        { type: 'list', items: [
            'Run /event refresh if a countdown looks stuck. It forces every active event and poll to update right away.',
            'Run /event cancel with the message link or the countdown channel when an event is called off.',
            'Run /event extend to add minutes to a running timer.',
            'Choose where new countdowns go with /event config event and /event config poll.',
            'Run /event config clean to delete old event and poll records. It keeps the last 30 days unless you pass a different number.'
        ] },
        { type: 'heading', text: 'Who Can Use It' },
        { type: 'list', items: [
            'Creating, cancelling, and extending need Manage Channels.',
            'Cleaning old records and forcing a refresh need Administrator.'
        ] },
        { type: 'commands', title: 'Commands Reference', items: [
            { cmd: '/create [message_link]', desc: 'Start a new event countdown, poll, or raid sign-up.' },
            { cmd: '/event refresh', desc: 'Update every active event and poll immediately.' },
            { cmd: '/event cancel [message_id]', desc: 'Cancel a running event or poll.' },
            { cmd: '/event extend [message_id] [minutes]', desc: 'Add minutes to a running timer.' },
            { cmd: '/event config event [category]', desc: 'Set the default category for event countdown channels.' },
            { cmd: '/event config poll [category]', desc: 'Set the default category for poll countdown channels.' },
            { cmd: '/event config clean [days]', desc: 'Delete event and poll history older than the chosen number of days.' }
        ] }
    ]
});

// The apps table listed "React with emoji", a menu the reaction cog no longer
// offers, and it named the menus as they were before they were shortened. The
// whole guide is replaced so the table matches what Discord actually shows.
replaceDoc('discord_apps', {
    id: 'discord_apps',
    icon: 'ph-cursor-click',
    title: 'Right-Click Apps',
    subtitle: 'Use SeanBot directly from Discord message and member context menus.',
    content: [
        { type: 'heading', text: 'How to Open an App' },
        { type: 'list', items: [
            'Right-click a message or member, choose Apps, then select the SeanBot action.',
            'On mobile, press and hold the message or open the member menu before choosing Apps.',
            'The same module, role, channel, and Discord permission checks used by slash commands still apply.',
            'Available apps include reporting, warnings, reaction tools, translation, reminders, time conversion, timezone lookup, event creation, and Wizard information.'
        ] },
        { type: 'commands', title: 'Common Apps', items: [
            { cmd: 'Apps > Report User', desc: 'Open a private user report form.' },
            { cmd: 'Apps > Vote Report', desc: 'Start a public vote report from a message.' },
            { cmd: 'Apps > Translate', desc: 'Translate the selected message.' },
            { cmd: 'Apps > Remind Me', desc: 'Create a reminder from a message.' },
            { cmd: 'Apps > Convert Time', desc: 'Convert times found in the selected message.' },
            { cmd: 'Apps > Ping Reactors', desc: 'Notify eligible members who reacted.' },
            { cmd: 'Apps > React w/ emojis', desc: 'Pick emojis from your own message for the bot to react with.' },
            { cmd: 'Apps > React w/ numbers', desc: 'Add the number reactions a message names, so it can be voted on.' },
            { cmd: 'Apps > Report Scam', desc: 'File a scam post in the scam library.' },
            { cmd: 'Apps > View ID', desc: 'Copy a member\'s Discord ID.' },
            { cmd: 'Apps > View Wizards', desc: 'See a member\'s registered Wizard101 wizards.' }
        ] }
    ]
});

// Replace the retired channel workflow with the member-facing wizard registry guide.
replaceDoc('wizard_info', {
    id: 'wizard_info',
    icon: 'ph-user-list',
    title: 'W101: Wizard Registry',
    subtitle: 'VIP servers only - every member\'s wizards in one place, with badges, claims and guild stats.',
    content: [
        { type: 'heading', text: 'What it does' },
        { type: 'text', text: 'The registry keeps track of every member\'s Wizard101 wizards: name, school, level, any guild badges they hold, when they joined your in-game guild, and whether they\'re still in it. Members sign their own wizards up, so nobody on staff has to chase wizard posts around a channel.' },
        { type: 'callout', variant: 'warning', title: 'VIP servers only', text: 'The Wizard Registry is a feature for VIP servers. Want it on yours? DM me on Discord and I\'ll switch it on.' },
        { type: 'heading', text: 'The paste format' },
        { type: 'text', text: 'One wizard per line. `Sean IronStone death 170` is all you need. The long form the game reader spits out works too: `Sean IronStone - Death - Lv 180 - member since 2024-01-09.` Badges and join dates are optional - a line without them leaves what\'s already stored alone.' },
        { type: 'heading', text: 'Getting started' },
        { type: 'list', items: [
            'Open the Wizard Config page in the dashboard and switch member self-service on.',
            'Pick a channel and press Post panel. Members press that panel to add or fix their own wizards.',
            '/wizard unregistered shows who hasn\'t added anything yet, and /wizard remind DMs them for you.',
            '/wizard unassigned shows wizards nobody has claimed yet. Assign each one to the member it belongs to.',
            'Once a month, hand SeanBot the in-game guild list. Levels update in place, badges and join dates get recorded, and anyone who left the in-game guild gets flagged. Nothing gets deleted.',
            'You can paste the list yourself on the Wizard Config page, or let the scan machine push it for you - that\'s sync_guild.bat, the file that sits next to the roster scripts. Both do the same thing.'
        ] },
        { type: 'heading', text: 'Claiming wizards' },
        { type: 'text', text: 'Members can claim the wizards nobody has registered: /wizard claim picks from the unassigned wizards, and /wizard claimpanel posts a panel that does the same for anyone who presses it. A moderator works the queue with /wizard claims, and nothing is added to a member until it is approved, so a wizard another member has already asked for is left alone until that claim is settled.' },
        { type: 'heading', text: 'Guild stats and recruit' },
        { type: 'text', text: '/wizard statspanel posts one message in a channel and keeps it current, with the guild\'s members, how those members break down by school (and how many of each school are at the level cap), and its activity as the registry knows them. Running it again in the same channel refreshes that panel rather than posting a second one.' },
        { type: 'text', text: '/wizard guildstats re-posts the guild\'s latest recruit report, the import that says how long each member has been in the in-game guild, and the same scan\'s count of every school in the guild - one total, and how many of those are at the level cap. The same list is where the badges come from, and on the Wizard Config page a badge can be mapped to a Discord role: the role goes on when the badge does, arrives over a join, and Sync roles now applies the mapping to everyone already in the server.' },
        { type: 'commands', title: 'Commands Reference', items: [
            { cmd: '/wizard setup', desc: 'Register, update, or remove your own wizards one step at a time.' },
            { cmd: '/wizard list [member]', desc: 'Show the wizards registered to a member.' },
            { cmd: '/wizard all [school]', desc: 'Show every member and their wizards, optionally filtered to one school.' },
            { cmd: '/wizard register [member]', desc: 'Register wizards for a member by pasting lines.' },
            { cmd: '/wizard remove [name] [member]', desc: 'Remove one of a member\'s wizards by name.' },
            { cmd: '/wizard panel [channel]', desc: 'Post the permanent panel members press to register.' },
            { cmd: '/wizard unregistered [role]', desc: 'List the members who have registered no wizards.' },
            { cmd: '/wizard remind [role] [limit]', desc: 'DM the members who still have no wizards registered.' },
            { cmd: '/wizard unassigned', desc: 'Show the wizards nobody is registered to, and assign them.' },
            { cmd: '/wizard assign [wizard] [member]', desc: 'Move one unassigned wizard onto the member it belongs to.' },
            { cmd: '/wizard claim', desc: 'Claim the unassigned wizards that are yours.' },
            { cmd: '/wizard claimpanel [channel]', desc: 'Post the panel members press to claim their own wizards.' },
            { cmd: '/wizard claims', desc: 'Review the wizard claims waiting on a moderator.' },
            { cmd: '/wizard badges [channel] [badge]', desc: 'Post who holds each guild badge, grouped by badge.' },
            { cmd: '/wizard statspanel [channel]', desc: 'Post or refresh a guild stats panel in a channel.' },
            { cmd: '/wizard guildstats', desc: 'Show the latest recruit report: how long members have been in the in-game guild, and the guild\'s wizards by school.' }
        ] },
        { type: 'callout', variant: 'tip', text: 'Ticking a wizard off as removed doesn\'t delete it. Staff do that from /wizard unassigned or /wizard list, or by right-clicking a member and choosing Apps > View Wizards. Marked wizards stay on record, and if the next list names them again, they\'re back - no undo needed.' }
    ]
});

// The Polls & Event Rosters guide is authored here as a whole rather than patched
// field by field, because the flow it described changed shape: slots are built
// one at a time, members sign up from a menu built for them, waitlist promotions
// are announced, and a large roster continues instead of being cut off. Wording
// that lives in the generator survives the next normalize.
// The logging guide gains the one thing the logging system never recorded about
// itself: who changed its configuration. Authored here so the wording survives
// the next normalize.
insertSection('logging', 'Who Changed The Logging Settings', [
    'Every change to the logging configuration is recorded, whether it was made with a /log command or on this page. The entry says who made it and what actually moved: which events went off or came back on, where each category now reports, which channels were muted, and whether invite tracking, the deep-log archive, the integrity channel or the permission-health alerts changed. Webhook URLs are deliberately left out, because holding one is enough to post into the channel.',
    'The record is written even when the change was to turn logging off. Logging config is an always-on event: /log toggle, /log toggle_batch and the Event Toggles panels cannot switch it off, so silencing the log leaves an entry naming who silenced it and what they silenced. It is stored where no log channel is needed to hold it - the server\'s log archive, which the Server Logs page reads, and the change history kept for the server - so a server that never configured a destination still has the trail.',
    'Recent Changes at the bottom of the Logging page is that history, newest first: who made each change, whether it came from a command or from the page, and the lines that actually moved - the events that went off, the channel a category now reports to, the channel that was muted. A change that left the server with less logging than it had is flagged, so the entry that turned something off is the one you notice. The panel is a record rather than a control: it shows what happened, and the settings themselves are changed above it.',
    'A server that has gone quiet can see what happened and undo it. /log reset turns every event back on and records how many had been off, and /log status marks the always-on events inside their category, so the panel and the log channel agree about what is arriving.'
]);

replaceDoc('raidpolls', {
    id: 'raidpolls',
    icon: 'ph-users-three',
    title: 'Polls & Event Rosters',
    subtitle: 'Simple reaction polls, and sign-up polls with slots, caps and waitlists for anything that needs a roster.',
    content: [
        { type: 'heading', text: 'Overview' },
        { type: 'text', text: 'Use /poll create or the dashboard simple poll form when you need an easy reaction vote. Use /raidpoll when you need signup slots, caps, waitlists, and roster automation. Advanced polls are game-neutral: they work for Wizard101 raids and for any other game, activity, or community night. /raidpoll opens a guided wizard that builds the poll one piece at a time, with live feedback at every step before anything is posted. The wizard survives bot restarts: progress is saved as you go, running /raidpoll again offers to resume where you left off, and the buttons on an older wizard message keep working. Press Quick Form (experts) if you would rather fill the whole thing in at once.' },
        { type: 'heading', text: 'Building Slots One At A Time' },
        { type: 'text', text: 'Add Slot on the wizard message opens a three-field form: When?, What?, and Spots (optional). Enter a time such as Friday 20:00, tomorrow 18:00 or 2026-10-02 19:30, any event name, and a cap; leave Spots empty for unlimited signups. There is no format to separate by hand, and a time SeanBot cannot read is refused with the shape it wanted instead of being accepted silently. Every slot is listed back with its time and cap, and Manage Slots edits or removes the one you choose, so a full week can be checked before it is posted.' },
        { type: 'text', text: 'One form can build several nights. A raid that runs on three nights usually starts at the same hour each night, so name the nights and the clock once - Fri, Sat, Sun 20:00 - and all three slots are added together, sharing the name and cap you gave them. Different start times work the same way: Fri 20:00, Sat 21:00. Six nights is still one form, and the reply tells you how many slots landed.' },
        { type: 'text', text: 'A time SeanBot cannot read never costs you the rest of the form. The entry is kept, the wizard says which part it could not read, and pressing Add Slot again opens with your name, cap and attempt already filled in, so only the time needs fixing. If you have a raid on the list already, Add Another Night on the Manage Slots panel copies its name, cap and time for you to change the one field that differs.' },
        { type: 'text', text: 'Paste List opens the schedule box instead, one slot per line, for a schedule you already have written down. It is the fastest path once you know the format, and it is the same format the dashboard advanced poll form takes. Menu polls carry a sign-up button; reaction polls also add one reaction per slot.' },
        { type: 'heading', text: 'Schedule Format For Pasted Lists' },
        { type: 'text', text: 'Each line is a time, a separator, the event name, and an optional cap in brackets: tomorrow 20:00 - Weekly Boss [8], Saturday 18:00 | Big Raid, Friday 21:00: Community Night [12], or 2026-12-20 15:00 ~ Endgame Run [6]. Separators can be a dash, pipe, tilde, semicolon, or a colon right after a clock time. Relative times such as tomorrow 20:00 or Friday 21:00 work as well as full dates, and a time in the past is reported as an error rather than scheduled.' },
        { type: 'heading', text: 'Signing Up: What Members See' },
        { type: 'text', text: 'Every event poll message carries a Sign Up button. Pressing it opens a private menu built for the member who pressed it, so one member signing up never changes what anyone else is looking at. Each entry shows the slot name and its time in that member\'s own timezone, and says how full the slot is: spots free, full with a waitlist, or unlimited. A member who has never saved a timezone sees UTC and a pointer to /timezone set.' },
        { type: 'text', text: 'The slots a member already holds arrive ticked, including waitlist places, and a tick saves straight away, so there is no Save button to forget. Untick a slot to drop out of it, or press Clear My Signups to leave everything at once. A ticked list means "these are the slots I can attend", so the menu always shows that member\'s complete current set.' },
        { type: 'heading', text: 'Caps, Waitlists, And Promotions' },
        { type: 'text', text: 'A cap fills first come, first served. Once it is full, further signups join the waitlist and the member is told they are on it. When somebody leaves a capped slot, the next member on its waitlist is promoted automatically and SeanBot sends them a direct message naming the slot they are now in. Raising a slot cap does the same thing: the freed places go to the waitlist in order, and lifting a cap altogether lets everyone who was waiting in. Lowering a cap works in reverse - the members past the new limit move to the waitlist and are told, because a cap that does not move anyone is only a number - and they take the front of the queue, so they are the first back in if the cap rises again. If a promoted or moved member has their direct messages closed, the poll channel is used instead, because finding out where you stand is the whole point of the notice.' },
        { type: 'heading', text: 'The Roster' },
        { type: 'text', text: 'The poll message is the roster. Each slot is listed with its number emoji, name, time, and a count such as [8/8] or [5] for an uncapped slot, with the signed-up members beneath it (up to twelve names, then a count) and the waitlist on its own line below that. The count is always exact, so a long member list never hides how full a slot really is.' },
        { type: 'text', text: 'Large polls keep every slot. A roster too long for one embed continues onto further embeds in the same message, and a slot is never split between them. If a schedule is so large that even that cannot hold it, the last embed says how many slots are missing and points at the Sign Up menu, which always lists all of them.' },
        { type: 'heading', text: 'Simple Reaction Polls' },
        { type: 'text', text: '/poll create posts one embed with 2-20 answer choices, each reacted with the number at its position. The question is the embed title, members vote by reacting, and staff can close it with /poll close plus the poll message ID to lock in the final totals. You can add an optional poll end time, and date-like answer text is rewritten into Discord timestamps by default (the timestamps option turns that off). The dashboard can create simple polls, preview them beside the form, and save common polls as templates for later.' },
        { type: 'heading', text: 'Answers With Their Own Emoji' },
        { type: 'text', text: 'Start an answer with an emoji and that answer is reacted with the emoji instead of its number. Write \ud83c\udfaf Movie night as the fifth answer and the line reads \ud83c\udfaf Movie night, reacted with \ud83c\udfaf: the emoji takes the place of the number in the line, so the answer reads as you wrote it. One message cannot be reacted with the same emoji twice, so an emoji a number already answers with, or one an earlier answer took, stays in the words instead, and an answer that is only an emoji keeps its number. The poll still carries one reaction per answer, so it still stops at 20. If Discord refuses an emoji the bot cannot use (another server\'s upload, or one deleted since it was typed), that answer falls back to its number and keeps its own emoji in the words, so nothing you wrote disappears. The dashboard preview draws the same emoji beside each answer, so what the form shows is what gets posted.' },
        { type: 'heading', text: 'Poll Templates' },
        { type: 'text', text: 'On the Poll Manager page, write a question and its answers, then save them as a template. Later, choose the template to refill the form. This suits weekly raids, meeting votes, event times, and repeated server questions.' },
        { type: 'heading', text: 'Dates And Discord Timestamps' },
        { type: 'text', text: 'In /poll create, in a slot you add, and in the dashboard forms, SeanBot turns a date or time into a Discord timestamp, which Discord renders in each reader\'s own local time. Write dates like 29.07.2026 20:00, 2026-07-29 20:00, July 29 2026 8 PM, 29 July 20:00, tomorrow 8 PM, Friday 20:00, or Sunday 26 July 2026 18:00. Conversion uses the creator\'s saved timezone, so set yours with /timezone set (or let /timezone detect work it out) before building a poll. The Simple Poll Timestamps guide covers exactly when timestamps appear, what happens when a poll closes, and how to turn conversion off.' },
        { type: 'heading', text: 'Splitting Into Separate Polls' },
        { type: 'text', text: 'A schedule often covers more than one raid, and one long signup list is hard to read. On the review screen, Post as Separate Polls makes one poll per raid name instead: every Big Raid night becomes a poll of its own, with its own roster, its own caps, and its own banner. Post as One Combined Poll keeps the whole week on a single embed with one running numbering. The review lists what splitting would make before you choose it - the raid names, how many slots each holds, and whether each one has artwork - so the choice is made with the result in sight.' },
        { type: 'text', text: 'Grouping follows the name you gave each slot, and only the name: spelling, capitals, and extra spaces do not matter, so Big Raid and big  raid are the same raid and land in one poll. Give slots names you actually use in the game and the polls come out the way you would have drawn them by hand. The dashboard advanced poll form offers the same choice, and groups by the same rule.' },
        { type: 'heading', text: 'Per-Raid Banners' },
        { type: 'text', text: 'Raid Banners on the review screen is where separate polls get their artwork. It lists every raid in the schedule with how many slots it holds and which banner it will use, and picking one shows that banner so you can see what members will see before anything is posted. Set Banner URL takes any image link, Forget Choice drops your pick so the raid falls back to what the server normally uses, and Clear Choice removes the raid\'s remembered banner as well.' },
        { type: 'text', text: 'A banner is chosen by how specific it is: the one you set for this poll wins, then the banner this server has used for that raid before, then the single banner typed for the whole poll, then the built-in preset art for that event name. A raid with none of those is posted without a banner rather than borrowing another game\'s artwork, and choosing no banner on purpose sticks: it is never quietly replaced by a preset.' },
        { type: 'text', text: 'A banner you set is remembered for the server, keyed by the raid name, so next week\'s schedule arrives already dressed and setting it up is a one-time job per raid. Clearing one is remembered too, so a raid you deliberately left plain stays plain. Combined polls use the banner you gave the poll in the wizard, or a banner-free embed if you did not set one.' },
        { type: 'heading', text: 'Slot Limits' },
        { type: 'text', text: 'An event poll holds up to 20 slots whatever its sign-up style, whether it uses the sign-up menu, reactions, or both. A simple reaction poll holds 2-20 answers. Extra lines pasted into a schedule are reported and truncated rather than dropped in silence.' },
        { type: 'heading', text: 'Editing A Posted Poll' },
        { type: 'text', text: 'Admin Options on a live poll opens the panel that edits its title, its close time, and its schedule. A slot that keeps its time keeps its signups too, so renaming an event or changing a cap does not disturb the roster; a slot you delete takes its signups with it, so check the roster afterwards. Export Roster lists the members of a slot for copy-paste, Integrations turns a slot into a TimePing or voice countdown, and Clone Poll repeats the poll for next week. A closed poll\'s message carries Finalize Roster, Repost and Delete Poll, so its schedule can be repeated straight from the poll itself.' },
        { type: 'heading', text: 'Posting The Same Schedule Again' },
        { type: 'text', text: 'A weekly schedule is nearly always last week\'s schedule with the dates moved on, so SeanBot remembers the last schedule a server posted and offers it back. Run /raidpoll and it asks Same as last time? before opening a fresh wizard: one button posts the whole thing again - title, close time, every slot, every cap, and the raid banners - and Start a fresh poll instead builds a new one. The offer is only made for a schedule posted in the last 90 days, so a schedule the server has moved on from cannot come back by accident.' },
        { type: 'text', text: 'Dates move on by whole weeks, so every weekday, clock time and gap between slots is exactly as it was - a Friday-to-Sunday run stays a Friday-to-Sunday run instead of being torn apart by the first date that is already in the past. The review above the buttons shows which dates each choice would post, and warns how many of the original dates have gone if you choose to keep them. A schedule that went out as one poll per raid comes back the same way, and each raid\'s banner is looked up fresh, so a raid gets this week\'s artwork rather than last week\'s.' },
        { type: 'text', text: 'Any poll can also be repeated from its own message. On a closed poll - the one people actually repeat - the message buttons offer Repost beside Finalize Roster and Delete Poll, with the same choice between next week\'s dates and the originals. Reposting makes that schedule the new same as last time, so the offer always moves you forward one week.' },
        { type: 'commands', title: 'Commands Reference', items: [
            { cmd: '/poll create', desc: 'Create a quick reaction poll with 2-20 answers, an optional poll end time, and the timestamps option. An answer that starts with an emoji is reacted with that emoji.' },
            { cmd: '/poll close', desc: 'Close a simple reaction poll and replace the embed with final vote totals (the Ends line is dropped; timestamps inside answers stay).' },
            { cmd: '/raidpoll', desc: 'Open the guided wizard for an event poll: title, close time, and one slot at a time with caps and waitlists, for any game.' }
        ] },
        { type: 'callout', variant: 'tip', title: 'Set your timezone first', text: 'Set your timezone before you build a poll. /raidpoll reads times like Friday 20:00 through your saved timezone, and each member sees their own version of every slot in the sign-up menu.' }
    ]
});

const setupEnhancements = {
    raidpolls: [
        'Set your own timezone first with /timezone set, or let SeanBot work it out with /timezone detect. Slot times, close times, and every member menu read from saved timezones.',
        'Confirm SeanBot can Send Messages, Embed Links, and Add Reactions where polls are posted, and that everyone who posts polls has Manage Channels, which /raidpoll requires. Manage Messages lets SeanBot tidy the reaction fallback on a reaction poll.',
        'Run /raidpoll, give the poll a title and a signups-close time, then press Add Slot once per event and post it with Review & Post. If one raid runs several nights on the same hour, put them in the one When box - `Fri, Sat, Sun 20:00` - and it adds all of them.',
        'Name slots after the activity you actually run, then press Raid Banners on the review screen and give each raid its artwork once - the server remembers it for every later schedule.',
        'Test the waitlist before you rely on it: cap one slot at 1, sign two members up, then have the first leave and watch the promotion notice arrive.',
        'Next week, run /raidpoll and take the Same as last time? offer: it reuses the title, the close time, every slot, every cap and the raid banners, and moves the dates on by whole weeks. Keep Paste List for a schedule you have written down by hand.'
    ],
    antiraid: ['Enable Anti-Raid in Module Settings.', 'Choose trusted roles, safe domains, alert channels, and a quarantine role below SeanBot.', 'Turn on Canary mode first so detections are logged without automatic punishment.', 'Run /antiraid audit and /antiraid simulate, review false positives, then enable enforcement.', 'Use channel sensitivity and role or channel multipliers only after the base setup behaves correctly.'],
    moderation: ['Place SeanBot above every member and role it must moderate.', 'Give staff the specific Discord permissions required for each action instead of Administrator where possible.', 'Configure moderation and dashboard-action logs before staff begin using commands.', 'Test kick, timeout, purge, lock, and archive behavior in a private channel with a test role.'],
    warn_cog: ['Confirm the warnings database and Logging module are available.', 'Use /modpreset set to create consistent reasons for common staff actions.', 'Test /warn add on a test member, review /warn list, then clear the test warning.', 'Limit warning management to trusted moderator roles through Discord command permissions and dashboard access.'],
    reports: ['Enable Public Reports and choose the public review channel and log channel.', 'Choose which roles may start reports, vote, review, force a decision, or close a report.', 'Set approval and decline thresholds in Voting & Thresholds; use Access & Actions only for who may perform each action.', 'Submit a test report, vote, withdraw a vote, and confirm the status bar and dashboard detail view update.', 'Verify approval and decline actions are recorded in the configured staff logs.'],
    calendar: ['Enable Events and choose the calendar channel with /calendar set_channel.', 'Confirm SeanBot can send embeds and read message history in that channel.', 'Create or schedule a test event, then use /calendar view to verify it appears.'],
    raids: ['Choose the raid channel with /set_raid_channel.', 'Confirm event staff can create, edit, lock, and cancel raids.', 'Create a short test raid and verify signup controls, reminders, and logs before announcing a real event.'],
    autopin: ['Enable the Engagement module.', 'Set the default reaction threshold and trigger emoji.', 'Exclude private, staff, or high-volume channels that should never auto-pin.', 'Add channel overrides only where a different threshold is genuinely needed.', 'Test with a staff message and remove the test pin afterward.'],
    reactions: ['Enable Emoji Analytics if you want historical reaction statistics.', 'Ensure SeanBot can Read Message History and Add Reactions in participating channels.', 'Use the reaction commands for statistics; use Reaction Pings only when you intend to notify reactors.', 'Configure ignored channels before collecting data from private areas.'],
    autoreply: ['Each member can use /r set to define their mention reply, then /r toggle to pause or resume it.', 'Use /r remove to delete the saved reply.', 'Administrators can clear an inappropriate reply with /admin clear.', 'Use server rules and logging to prevent replies from being used for harassment or unwanted mentions.'],
    voicestats: ['Enable Voice Analytics in Module Settings.', 'Confirm the bot can View Channels and observe voice state updates in the channels you want measured.', 'Exclude or restrict private channels according to your server privacy policy.', 'Allow enough activity to collect before expecting meaningful leaderboards, loyalty, streak, or graph results.'],
    returning_roles: ['Create the returning-member role and place it below SeanBot.', 'Run /returning_role set with the role to assign when eligible members rejoin.', 'Use /returning_role view to confirm the saved role.', 'Test with a controlled account before relying on the automation.'],
    activitytracker: ['Create active and inactive roles and place both below SeanBot.', 'Run /activity setup or use Server Counters > Activity Tracker Settings.', 'Choose a threshold that matches how often your community normally participates.', 'Review the first role update cycle before enabling the feature for a large member base.'],
    general_sys: ['No module setup is required for basic server lookup commands.', 'Use /dashboard for configuration and /staff diagnose when a feature cannot access a channel or role.', 'Use /serveradmin helpers only after checking Discord role hierarchy and audit logging.']
};

for (const [id, items] of Object.entries(setupEnhancements)) {
    insertSetup(id, 'Setup & Verification', items);
}

const commandReplacements = {
    '/warn preset [key]': [
        { cmd: '/modpreset set [key] [reason]', desc: 'Save a reusable moderation reason.' },
        { cmd: '/modpreset list', desc: 'List saved moderation reasons.' },
        { cmd: '/modpreset warn [member] [preset]', desc: 'Warn a member with a saved reason.' }
    ],
    '/brand set [key] [value]': [], '/brand view': [], '/brand clear': [],
    '/countdown create [title] [time]': [{ cmd: '/timeping schedule', desc: 'Schedule a timed ping through the guided command.' }],
    '/countdown list': [{ cmd: '/timeping my-events', desc: 'List timed events you created.' }],
    '/tempvc setup [category]': [],
    '/tempvc claim': [{ cmd: '/vc claim', desc: 'Claim ownership of an eligible temporary voice channel.' }],
    '/tempvc save [template]': [{ cmd: '/vc save', desc: 'Save the current temporary voice channel as a personal template.' }],
    '/tempvc load [template]': [{ cmd: '/vc load', desc: 'Load a saved temporary voice channel template.' }],
    '/tempvc name [new_name]': [], '/tempvc limit [count]': [], '/tempvc lock': [], '/tempvc unlock': [],
    '/activity status': [], '/activity refresh': [],
    '/starboard setup [channel]': [{ cmd: '/star set [channel]', desc: 'Set the starboard channel and basic options.' }],
    '/starboard threshold [num]': [{ cmd: '/star advanced', desc: 'Configure star threshold, age, color, and self-star rules.' }],
    '/starboard channel': [{ cmd: '/star info', desc: 'View the active starboard channel and settings.' }],
    '/starboard stats server': [{ cmd: '/star stats dashboard', desc: 'Open server starboard statistics.' }],
    '/starboard stats user [member]': [{ cmd: '/star stats leaderboard', desc: 'View the starboard member leaderboard.' }],
    '/reactionping menu': [],
    '/reactionping type [method]': [{ cmd: '/autoping type [method]', desc: 'Choose direct mentions or a temporary role.' }],
    '/reactionping roles': [{ cmd: '/autoping roles', desc: 'Choose staff roles allowed to ping reactors.' }],
    '/reactionping limits [max]': [{ cmd: '/autoping limits', desc: 'Set reactor notification limits.' }],
    '/reactionping authors': [{ cmd: '/autoping authors', desc: 'Control whether message authors may ping their own reactors.' }],
    '/r admin clear [user]': [{ cmd: '/admin clear [user]', desc: 'Delete another member\'s saved reply.' }],
    '/remindme [time] [text]': [{ cmd: '/reminders', desc: 'Open your reminder manager.' }],
    '/translate [text] [to_lang]': [{ cmd: 'Apps > Translate', desc: 'Right-click a message and translate it from Discord\'s Apps menu.' }],
    '/translate channel [lang]': [],
    '/threadwatch add [thread]': [], '/threadwatch list': [], '/threadwatch remove [thread]': [], '/threadwatch setup': [],
    '/voice claim': [], '/voice kick [member]': [], '/voice ban [member]': [],
    '/stats setup': [{ cmd: '/counter setup', desc: 'Create counters from the guided setup.' }],
    '/stats channels': [{ cmd: '/counter list', desc: 'List active server counter channels.' }],
    '/stats refresh': [{ cmd: '/stats overview', desc: 'View current server statistics.' }],
    '/slap [user]': [{ cmd: '/slap user [member]', desc: 'Send a playful slap interaction to a member.' }]
};

for (const doc of docs) {
    for (const item of doc.content || []) {
        if (item.type !== 'commands') continue;
        item.items = item.items.flatMap((command) => commandReplacements[command.cmd] ?? [command]);
        const commandNames = new Set();
        item.items = item.items.filter((command) => {
            if (commandNames.has(command.cmd)) return false;
            commandNames.add(command.cmd);
            return true;
        });
    }
}

const antiRaidDoc = docs.find((doc) => doc.id === 'antiraid');
if (antiRaidDoc) {
    for (const item of antiRaidDoc.content || []) {
        if (item.type !== 'list') continue;
        item.items = item.items
            .filter((entry) => !entry.includes('AutoMod Filters'))
            .map((entry) => entry.replace('Anti-Nuke Risk Score shows', 'The integrated Risk Score view shows'));
    }
}

const raidPollsDoc = docs.find((doc) => doc.id === 'raidpolls');
if (raidPollsDoc) raidPollsDoc.title = 'Polls & Event Rosters';

// The raids guide predates signup sheets, roster posting and the board history
// command, so it is extended here rather than hand-edited into a file the next
// run rewrites. Signup sheets are a different thing from the polls above: a poll
// collects signups, a sheet is the roster a host builds a run from.
insertSection('raids', 'Signup sheets and rosters', [
    'A signup sheet is posted with /raidsignup: say what is running (a raid, a gold key run, or a custom event), the date and time in your own timezone, how long it lasts, and who is hosting. The guided setup walks you through the choices, and the quick form takes the same answers as options in one command.',
    'Roles go in one field, comma separated, and a pipe starts a new group: Tank: Bear, Ice | Healer: Life puts the first two under a Tank heading and the healer under its own. Up to twelve roles fit on a sheet, and /raid_defaults stores the set a raid opens with, so a weekly run is not retyped every week.',
    '/set_raid_roster_channel names the channel finished rosters are posted in; leave it empty to clear it. A posted roster keeps the raid, its date, the duration, the roles and the host, so the same sheet can go out again, and a channel that has been deleted is not a reason to lose it. /raid history reads one board back - what it is, who is on it, and how it got there - including boards that have already ended.',
    'A sheet can draw each signer as a real mention or as their display name, and the board itself never pings anyone, whoever it names.'
]);

addCommands('raids', [
    { cmd: '/raidsignup', desc: 'Post a signup sheet for a raid, a gold key run, or a custom event.' },
    { cmd: '/raid_defaults', desc: 'Set, show, or clear the roles a raid sheet opens with.' },
    { cmd: '/set_raid_roster_channel [channel]', desc: 'Choose where finished rosters are posted, or clear it.' },
    { cmd: '/raid history [msg_id]', desc: 'Read one board back, including boards that have already ended.' }
]);

// Border colour and icon come from the variant (note / tip / warning) in
// index.js's CALLOUT_VARIANTS, so the per-callout `icon` field is stripped and
// an unrecognised variant falls back to a plain note.
const CALLOUT_VARIANTS = new Set(['note', 'tip', 'warning']);
for (const doc of docs) {
    for (const item of doc.content || []) {
        if (item.type !== 'callout') continue;
        delete item.icon;
        if (!CALLOUT_VARIANTS.has(item.variant)) item.variant = 'note';
    }
}

const wordingReplacements = new Map([
    ['Precision hit calculators', 'Damage calculators'],
    // `/raid start` opens the same wizard as `/raidsignup` now, so the old
    // "modal form" line describes a flow that no longer exists.
    ['Open modal form to build and publish a new raid signup.', 'Open the guided setup - the same one /raidsignup posts with.'],
    ['one question - what kind of server is this - and turns on', 'one question about what kind of server this is, and turns on'],
    ['VIP servers only - every member', 'VIP servers only. Every member'],
    ['join dates are optional - a line', 'join dates are optional. A line'],
    ["push it for you - that's sync_guild.bat", "push it for you. It's sync_guild.bat"],
    ['every school in the guild - one total', 'every school in the guild: one total'],
    ['back - no undo needed', 'back, with no undo needed'],
    ['kept for the server - so a server', 'kept for the server, so a server'],
    ['actually moved - the events', 'actually moved, the events'],
    ['reads one board back - what it is, who is on it, and how it got there - including', 'reads one board back: what it is, who is on it, and how it got there, including'],
    ['clock once - Fri, Sat, Sun 20:00 - and all three', 'clock once, as Fri, Sat, Sun 20:00, and all three'],
    ['posts the whole thing again - title, close time, every slot, every cap, and the raid banners - and Start', 'posts the whole thing again, with its title, close time, every slot, every cap, and the raid banners. Start'],
    ['exactly as it was - a Friday', 'exactly as it was. A Friday'],
    ['On a closed poll - the one people actually repeat - the message', 'On a closed poll, the one people actually repeat, the message'],
    ['one When box - `Fri, Sat, Sun 20:00` - and it', 'one When box as `Fri, Sat, Sun 20:00`, and it'],
    ['in the Buttons step - not by Discord', 'in the Buttons step, not by Discord'],
    ['still toggles or adds - the small action', 'still toggles or adds. The small action'],
    ['at all - the button STYLE decides', 'at all, and the button STYLE decides'],
    ['right below it - it fills in', 'right below it, and it fills in'],
    ['Toggle Role - adds if missing', 'Toggle Role: adds if missing'],
    ['Add Role - only ever', 'Add Role: only ever'],
    ['Remove Role - only ever', 'Remove Role: only ever'],
    ['Private Reply - visible only', 'Private Reply: visible only'],
    ['Public Reply - visible to', 'Public Reply: visible to'],
    ['DM Reply - sends the clicker', 'DM Reply: sends the clicker'],
    ['Private Embed Reply - ephemeral', 'Private Embed Reply: ephemeral'],
    ['Random Reply - picks one', 'Random Reply: picks one'],
    ['Dismiss Message - removes the bot', 'Dismiss Message: removes the bot'],
    ['Role Menu Button - no payload text needed', 'Role Menu Button needs no payload text'],
    [' - Primary style - ', ', Primary style, '],
    [' - Secondary style - ', ', Secondary style, '],
    [' - Success style - ', ', Success style, '],
    [' - Danger style - ', ', Danger style, '],
    [' - Link Out style - ', ', Link Out style, '],
    [' - payload ', ', payload '],
    ['Agree and Get Access - Toggle Role', 'Agree and Get Access: Toggle Role'],
    ['Done Reading - Dismiss Message', 'Done Reading: Dismiss Message'],
    ['Enter Giveaway - Add Role', 'Enter Giveaway: Add Role'],
    ['Try Your Luck - Random Reply', 'Try Your Luck: Random Reply'],
    ['Leave Giveaway - Remove Role', 'Leave Giveaway: Remove Role'],
    ['General Support - DM Reply', 'General Support: DM Reply'],
    ['Report a Bug - Private Embed Reply', 'Report a Bug: Private Embed Reply'],
    ['copies badge - those rows', 'copies badge. Those rows'],
    ['idempotent - running it again', 'idempotent. Running it again'],
    ['would also go through - use them sparingly', 'would also go through, so use them sparingly'],
    ['in words - tomorrow morning, in two hours - and', 'in words, such as tomorrow morning or in two hours, and'],
    ['are suggestions - the important part', 'are suggestions. The important part'],
    ["hold it - the server's log archive", "hold it: the server's log archive"],
    ['in reverse - the members past', 'in reverse: the members past'],
    ['is only a number - and they take', 'is only a number, and they take'],
    ['before you choose it - the raid names', 'before you choose it: the raid names'],
    ['has artwork - so the choice', 'has artwork, so the choice'],
    ['its artwork once - the server remembers', 'its artwork once, and the server remembers'],
    ['or Friday 20:00 - Beastmoon practice', 'or Friday 20:00 for Beastmoon practice'],
    [' - payload:', ', payload:'],
    ['Eliminate math guesswork during high-stakes raids.', 'Calculate expected damage for raids and regular combat.'],
    ['Instantly dispatch', 'Send'],
    ['instantly with autocomplete', 'with autocomplete'],
    ['Display elite players', 'Display players'],
    ['Instantly sync', 'Sync'],
    ['Instant Wizard101 pet stats', 'Wizard101 pet stats'],
    ['Instantly post', 'Post'],
    ['instant visual scam blocks', 'visual scam blocks'],
    ['massive official events', 'large official events'],
    ['Warn a user instantly', 'Warn a user'],
    ['Precision Event Reminders', 'Event Reminders'],
    ['Seamless timezone detection', 'Timezone detection'],
    ['SeanBot instantly creates', 'SeanBot creates'],
    // Command names that had drifted from the cogs. Both are group-level renames
    // (`statcap` -> `statcaps`, `archive_get` -> the `archive get` subcommand).
    ['/statcap statcaps ', '/statcaps '],
    ['/archive_get', '/archive get'],
    // Mention replies moved to the `/r` group, so the admin command is `/r admin clear`.
    ['/admin clear', '/r admin clear'],
    // Opening paragraphs that still read like a feature list rather than a person
    // explaining the module. Each pair below replaces a whole paragraph, so the new
    // text has to carry the same facts as the old one - check that before editing.
    ['Calculate expected damage for raids and regular combat. Multi-blade stacks, traps, auras, gear damage percentages, shadow pips, critical strikes, and pierce multipliers with exact numerical accuracy.',
        'Work out what a hit will land for before you commit to a raid or a normal fight. The calculation accounts for multi-blade stacks, traps, auras, gear damage percentages, shadow pips, critical strikes and pierce multipliers, and it rounds nothing off on the way.'],
    ['Eliminate waiting at dungeon gates. Post Team-Up boards for Waterworks, Darkmoor, or raids. Players join with one click, select their school, and get auto-created voice channels when full.',
        'Post a Team-Up board for Waterworks, Darkmoor or a raid, and let the team fill itself. Members join with one click, pick their school, and get a voice channel made for them once the team is full.'],
    ['Store and query boss cheat guides directly in Discord chat to execute flawless dungeon strategies.',
        'Keep your boss cheat sheets in Discord and pull them up mid-run instead of alt-tabbing to a wiki.'],
    ['Track your own Wizard101 house tapestry and bobblehead collection with simple list and toggle commands.',
        'Your own checklist of Wizard101 house tapestries and bobbleheads, ticked off with a command.'],
    ['Protect your community against raid bots, scam links, suspicious webhooks, invite abuse, and fast message bursts. SeanBot tracks temporary heat scores, supports canary mode for log-only testing, and can use quarantine roles when the bot has the needed role permissions. Scam bots that hide in voice-channel text chats are caught too: a member whose very first message in a voice channel\'s text chat carries two or more images is treated as a hard detection, with its own configurable response policy (quarantine by default) in the Threat Action Policies section.',
        'Raid bots, scam links, suspicious webhooks, invite abuse and message floods, watched as they arrive. Heat scores are temporary. Canary mode logs what it would have caught without punishing anyone, and a quarantine role can hold an account out of the way as long as the bot\'s role sits above it. Scam bots that hide in a voice channel\'s text chat are caught too: a first message there carrying two or more images counts as a hard detection, and the Threat Action Policies section decides what happens to it, quarantine by default.'],
    ['Maintain order across large servers with rapid enforcement actions, shadowbans, bulk message purges, and automated transcript exports.',
        'Warnings, timeouts, kicks, bans, shadowbans, bulk message purges and transcripts, each one carrying its reason and leaving a log entry behind it.'],
    ['Track member infractions, log warning histories, calculate active penalty points, and set automatic punishment thresholds.',
        'Every warning keeps its reason, the staff member who issued it and the date, so a case is something you can read back rather than a message buried in a channel.'],
    ['Stream server audit events (message edits/deletions, role updates, voice activity, member joins) to Discord log channels. Log Config can route everything into one all-logs channel for simple setup, or split categories into separate webhook channels for busy servers. Ban appeal, suggestion, and public report staff actions are handled by the Staff Workflows logging category.',
        'Message edits and deletions, role changes, voice activity, joins and leaves: every audit event lands in the log channel you point it at. Log Config can send the lot to one all-logs channel if that is all you want, or split the categories across separate webhook channels when the server is busy. Ban appeals, suggestions and public report actions are written by the Staff Workflows category.'],
    ['Give members a safe way to flag rule violations or harassment directly to moderators.',
        'A report button that does not announce itself: the member flags a message or a person, and only staff see that it happened.'],
    ['Keep raids, guild meetings, and community events on time. Admins can schedule reminders, link Discord Scheduled Events, or let SeanBot watch selected channels for event times. Members join reminder lists by reacting with the configured emoji.',
        'Reminders for the things people have to be told about: raids, guild meetings, anything with a start time. Staff schedule them by hand, link a Discord Scheduled Event, or point the bot at a channel and let it read the event time out of the post. Members join a reminder list by reacting with the emoji you chose.'],
    ['Eliminate timezone math for international gaming groups. Members can detect, set, view, compare, or clear their timezone, then use live community time maps and local-time conversions across the server.',
        'Nobody has to work out what 8 PM means for everybody else. A member sets a timezone once, or lets the bot detect it, and every poll close time, event reminder and timestamp printed afterwards arrives in their own local clock.'],
    ['Schedule gaming events with role signup embeds, localized event times, and strategy requirements.',
        'Put an event up with a sign-up embed, ping the roles that need to know about it, and show every member the start time in their own timezone.'],
    ['Monitor chat messages, voice attendance, reactions, and command activity to automatically reward active members.',
        'Counts messages, voice time, reactions and command use per member, then hands out the Active and Inactive roles on the schedule you set.'],
    ['SeanBot automatically pins messages that receive a set number of reaction emojis.',
        'Enough reactions and the message gets pinned. The count and the emoji are yours to set.'],
    ['Track community reaction activity, ping users who reacted to a message, and sweep bot reactions.',
        'Reaction counts for any message, animated emoji previews, and a ping to everyone who reacted. Stray bot reactions can be swept up as well.'],
    ['Unite allied communities. When Broadcast Team-Ups to Mesh is enabled in the source server and receiving servers, posting a Team-Up lobby broadcasts synced proxy embeds to partner boards. When the team forms, SeanBot creates linked threads so the cross-server team chat stays connected.',
        'A dungeon lobby that reaches past your own server. With Broadcast Team-Ups to Mesh switched on in both servers, posting a Team-Up mirrors it onto your partners\' boards, and once the team forms the threads are linked so the cross-server chat stays in one place.'],
    ['Members join a generator voice channel and SeanBot creates a private, custom voice channel for them with full owner controls.',
        'A member joins your generator channel and gets a room of their own, with its name, its user limit and its lock in their hands.'],
    ['Deploy interactive support panels where members click to open private ticket channels. Ticket channels are private as soon as they are created, staff members can claim tickets, assign tickets to another staff member or staff role from the dashboard, set priority levels, post internal notes, and close tickets from Discord or the dashboard with duplicate-close protection, transcript logging, optional transcript DMs, stored transcript fallback, and channel cleanup.',
        'Members press a button and get a private channel with staff in it. A ticket is private the moment it exists, staff can claim it, hand it to another staff member or staff role from the dashboard, tag its priority and leave internal notes, and close it from Discord or the dashboard. Closing twice is blocked, and the transcript is logged, optionally sent to the opener by direct message, and stored even when the log channel no longer exists.'],
    ['Draft, design, preview, and publish custom rich Discord embeds from the dashboard. The builder supports saved templates, automation triggers, buttons, reaction roles, and emoji text fields.',
        'Build a rich embed in the dashboard with a live Discord preview beside it, then publish it. An embed can be saved as a template, fired by a trigger such as a join or a keyword, or carried by buttons and reaction roles.'],
    ['Set custom text messages sent automatically when another member mentions you in chat.',
        'Each member writes their own reply, and it goes out whenever somebody mentions them. Pause it or delete it whenever you like.'],
    ['Right-click any message to set a reminder with natural date parsing.',
        'Right-click a message, say when, in words - tomorrow morning, in two hours - and the bot reminds you then.'],
    ['Translate messages across international gaming groups.',
        'Translation for the moment two members do not share a language: one message, a whole channel, or everything a single member posts.'],
    ['Monitors designated forum threads and prevents Discord from archiving them.',
        'Keeps the threads you name from being archived, so a slow forum post does not get locked halfway through.'],
    ['Rank members by voice dedication, track unbroken session records, and generate weekly graphs.',
        'How long each member spends in voice, the longest unbroken sessions, and weekly graphs of when the server is busy and when it is empty.'],
    ['Automatically generate live voice counter channels displaying server member counts.',
        'Voice channel names that update themselves: member counts, boosts, and anything else you have a number for.'],
    ['Set a specific role automatically granted to users who rejoin within a 2-year window.',
        'Mark a role as returnable and somebody who leaves and comes back inside the window gets it handed back without a moderator being asked.'],
    ['Connect multiple Discord servers into a shared network. A network can share forum threads, relay normal text channels, broadcast Team-Up requests, and show Beastmoon leaderboards across allied servers. Moderation-only tools such as tickets, ban appeals, public reports, and LOA stay local by default so private staff data is not leaked to partner servers.',
        'Link the servers you already trust and let chosen channels run as one. A network can share forum threads, relay ordinary text channels, pass Team-Up requests between boards, and show Beastmoon leaderboards across every server in it. The private side stays private: tickets, ban appeals, public reports and leave requests are local unless you deliberately open them up.'],
    ['Multiplayer Rock-Paper-Scissors style battle royales based on Wizard101 schools.',
        'Rock-paper-scissors, Wizard101 style: schools battle it out in voice chat until one of them is left standing.'],
    ['General utility commands providing bot latency metrics and RAM usage.',
        'Host numbers for the machine the bot runs on: latency, memory use, and whether it is keeping up.'],
    ['Automatically detect your timezone by entering local time.',
        'Work out your timezone from the local time you enter.'],
    ['Automatically create a ticket category, panel channel, and default panel.',
        'Create a ticket category, panel channel, and default panel.'],
    ['Deploy embed builder design dashboard.',
        'Open the embed builder design dashboard.'],
    ['The Leave of Absence (LOA) module allows staff members and community users to request temporary leave. Requests can be submitted directly via `/loa request` or through the Web Dashboard, with automatic role assignment/removal for the configured leave role, custom review channels, configurable auto-approval thresholds, and dashboard role checkboxes for user/admin access.',
        'Someone is going to be away for a while and the server should know. Staff and members file a request with `/loa request` or from the dashboard, an approver signs it off, and the leave role goes on and comes off by itself when they are due back. You choose the review channel, who may approve, and whether a short request can be auto-approved.']
]);

function cleanWording(value) {
    if (typeof value === 'string') {
        let result = value;
        for (const [before, after] of wordingReplacements) result = result.replaceAll(before, after);
        return result;
    }
    if (Array.isArray(value)) return value.map(cleanWording);
    if (value && typeof value === 'object') {
        for (const key of Object.keys(value)) value[key] = cleanWording(value[key]);
    }
    return value;
}

// Published guide text should read as plain prose, so typographic punctuation is
// normalised here (escaped, to keep this file free of the characters it strips).
function normalisePunctuation(value) {
    if (typeof value === 'string') {
        return value
            .replace(/\s*[\u2014]\s*/g, ', ')
            .replace(/\s*[\u2013]\s*/g, '-')
            .replaceAll('\u2019', "'")
            .replaceAll('\u2018', "'")
            .replaceAll('\u201c', '"')
            .replaceAll('\u201d', '"')
            .replaceAll('\u2026', '...');
    }
    if (Array.isArray(value)) return value.map(normalisePunctuation);
    if (value && typeof value === 'object') {
        for (const key of Object.keys(value)) value[key] = normalisePunctuation(value[key]);
    }
    return value;
}

docs.forEach(cleanWording);
docs.forEach(normalisePunctuation);

// Guide text is injected with innerHTML, so a literal angle bracket in the data
// parses as a tag and disappears: a `<title>` in one embed guide swallowed the
// rest of its article, and `/gpunish network add <guild_id>` lost the argument.
// Every display string is escaped here. Structural keys are left alone, since
// the renderer uses them as class names and identifiers rather than text.
const STRUCTURAL_KEYS = new Set(['id', 'icon', 'type', 'variant']);
function escapeDisplayMarkup(value, key) {
    if (typeof value === 'string') {
        if (STRUCTURAL_KEYS.has(key)) return value;
        return value.replaceAll('<', '&lt;').replaceAll('>', '&gt;');
    }
    if (Array.isArray(value)) return value.map((item) => escapeDisplayMarkup(item, key));
    if (value && typeof value === 'object') {
        for (const childKey of Object.keys(value)) {
            value[childKey] = escapeDisplayMarkup(value[childKey], childKey);
        }
    }
    return value;
}
docs.forEach((doc) => escapeDisplayMarkup(doc, 'doc'));

const quickstart = docs.find((doc) => doc.id === 'quickstart');
const core = docs.find((doc) => doc.id === 'core');
const ordered = [quickstart, core, ...docs.filter((doc) => doc !== quickstart && doc !== core)];
fs.writeFileSync(
    dataPath,
    `// SeanBot documentation. Normalized by scripts/rebuild_docs_data.js.\nconst docsData = ${JSON.stringify(ordered, null, 4)};\n`,
    'utf8'
);
console.log(`Wrote ${ordered.length} unique documentation guides to ${dataPath}`);
