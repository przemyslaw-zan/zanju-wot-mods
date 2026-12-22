# Zanju's Advanced Notifications

A notification window with tabs for World of Tanks, in the place of the native notification list. The mod is in development and is not released. Versions below 1.0.0 are internal, and the release workflow does not publish them.

## What the development build does

The bell in the garage footer opens the window of the mod. The native list stays as a fallback and for a comparison: hold Ctrl and click the bell to open it.

- The window shows the notifications of the native list, in the same order. It has six tabs of its own: Battles, Earnings, Expenses, Special, System and Other. Earnings holds what you achieved, such as research, elite levels and missions, and what your account got, such as rewards, gifts, sales and receipts. Special holds the cards and reminders of the limited events, such as Holiday Ops, the Advent Calendar and the exchange of the tokens for years of service, and the announcements of the Battle Pass and of the loot box events. Other holds the kinds that the rules do not know.
- The strongest signal of a notification chooses its tab (`categories.py`): the mod that sent it, its notification type, the type of its message, its template, and then the function that sent it. The tables of `known_kinds.py` have all kinds that the code of client 2.4.2.2 can send, each in one line. An invoice has one name for a credit and for a charge, so the sign of its amount also counts. A new kind, for example of a new event, is in no table. Its tab is a guess from the words of its name, because the client names its things by what they do, in English, in every language of the game. The log marks a guess with `rule=words`.
- The client itself draws the cards. The native list is a Flash view, and its cards are classes of the client. The client loads the Flash file of a mod into the same application domain. Thus the window makes the list of the client by its name and gives it the data of the native list (`ui/ZanjuNotificationList.as` and `flash_list.py`). Each card looks as in the native list, with its links, buttons and text selection, and a new card of a later client needs no work.
- A card of the client is 288 pixels wide. In a wider window, a card with text, or with text over one background picture, takes the whole width and keeps its height. The picture fills the width, and the card shows its middle: the top and the bottom lose the same part. A card with pictures of its own, such as a personal mission, stays in the middle. The client makes every card at least 80 pixels tall. The mod drops that minimum for a card with text only, so there is no empty space under a short text.
- The time over each card is the time when the mod got the notification, with seconds. The client hides the time on some cards, so the mod draws its own time, at the right side of the window for every card. A red dot before the time marks an unread notification.
- The tab Battles has a filter, "Manageable XP multiplier eligible". It shows only the battles that can take the multiplier now, and its label gives their number after a colon. The server keeps these battles in the stats of the account, and the battle results window of the client reads the same list.
- The right mouse button copies the selected text of a card.
- A notification is unread until you read it. Keep the mouse on its card for 0.2 seconds, and its dot fades away. A press on a button of the card reads it too. When you go to another tab or close the window, every notification of the tab that you leave is read. Each tab shows its count under its name, and after it the count of its unread notifications in parentheses, in red. That count is the number of the dots in the tab, and the bell shows the sum of all tabs.
- The client shows most notifications of the info group as a pop-up, and a pop-up also makes a notification read, as for the native bell (`popups.py`). Thus only the low priority of that group starts unread, because it shows no pop-up. Invitations and offers stay unread also after their pop-up. A notification that the client does not mark to notify is never unread. A success of the automatic repair or resupply after a battle is never unread either. The client forgets its count when the garage closes for a battle, but the mod keeps its read state for the session.
- While the window is open, the native pop-ups stay hidden, as for the native list. The window puts the model of the client in the list state of the native list. While the window holds that state, the mod shows each alert and adds each new notification to the count of the client, as the native list does.
- A press outside the window closes it, as the native list closes. Its own close button and the bell close it too. Its bottom right corner is 48 pixels from the right edge of the screen, above the footer, and you cannot move it. You can resize it with its left edge, its top edge and its top left corner. Python reads the mouse in each frame for this, because the client sends no focus event for a Flash view. While a mouse button is down after a press on the window, the window takes the mouse of the whole screen. Otherwise the garage turns the vehicle during a resize.
- The mod changes the bell through Python only (`bell.py`). It takes the press, puts the unread count of the window on the bell, and gives the tooltip its own text. Thus the mod needs no net.openwg.gameface. After an update of the client that breaks these hooks, the bell opens the native list again.
- A test adds a sample of each custom card of the client to the list, so that you can compare the native list with the window without a wait for each event (`samples.py`). Two standard cards are there too, a Battle Pass stage and a special offer, because their background must fit the width of the window. The samples are only on your computer. They go away when you remove them or when the garage closes for a battle, they never count as unread, and their buttons do nothing. The log tells which class of the client drew each card (`Cards:`).

### Log lines

The log gets these lines, for the design of the tabs and the filters:

- One line for each new kind of notification in a session (`Inventory:`): its type, source, template, renderer, layout, sender, mod, the translations that the sender uses, native group, style and tab, and the rule of the tab (`flag`, `name` or `words`), with the start of its text.
- The packages of the events, when the mod starts (`Event packages of the client:`).
- The outline of the data of the first server message of each kind (`Server data of`): the values of the first levels, and the size of the deeper parts.
- The battles that can take the manageable XP multiplier, each time they change (`Manageable XP multiplier:`).
- The unread count of the mod and the count of the client for each native tab, each time one of them changes (`Unread: mod`).
- The class of the client that drew each card of a tab, with its height (`Cards:`).

## Deploy

1. Close World of Tanks.
2. If `mods/2.4.2.2` of the game has a package with the name `zanju.notificationcenter_*.wotmod`, delete it. The mod had that name up to version 0.0.37.
3. Run `zwm cycle advanced-notifications`.
4. Start the game, and click the bell in the garage footer.
5. To compare the custom cards, hold Ctrl and Shift and click the bell. The same click again removes the samples.

## What was measured

On 17 December 2026, version 0.0.21 showed that the bell forgets its count when the garage closes for a battle, as the code of the client says (`NotificationsModel.cleanUp`). Before a battle the bell counted 6, and after it 3: only the messages of that battle.

On 19 December 2026, version 0.0.33 showed that the client lists the packages of its events, and that the bytecode of a sender gives the names of its translations. Three sessions had 36 kinds of notifications, and none of them landed in Other.

On 20 December 2026, version 0.0.38 showed that Python alone changes the press, the count and the tooltip of the bell. The client writes one warning to its log for each press, `window is not loaded by event`, because the press opens no native list.

## Open questions

- Does the filter of the tab Battles match the battles that the battle results window offers? The log lists the battles of the server (`Manageable XP multiplier:`).
- What tells a web notification of a Tour mission in another language? On 19 December 2026 the log named only `custom_action` for its button, so a rule finds it by its English text.
