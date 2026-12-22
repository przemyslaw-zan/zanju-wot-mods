package {
    import flash.display.DisplayObject;
    import flash.display.Shape;
    import flash.display.Sprite;
    import flash.display.Stage;
    import flash.events.Event;
    import flash.events.MouseEvent;
    import flash.geom.Point;
    import flash.text.TextField;
    import flash.text.TextFieldAutoSize;
    import flash.text.TextFormat;
    import flash.utils.Dictionary;
    import flash.utils.getDefinitionByName;
    import flash.utils.getQualifiedClassName;
    import flash.utils.getTimer;
    import net.wg.infrastructure.base.AbstractView;

    // The notification window. The client itself draws the cards (18 December 2026).
    //
    // The native list draws each card with ServiceMessageItemRenderer of lobby.swf, which makes the
    // custom layouts from serviceMessageComponents.swf and registers the Gameface views of the
    // client. The client loads the SWF of a mod into its own application domain (LoaderManager), so
    // this view makes the list of the client by its name and gives it the same data. Thus each card
    // looks as in the native list, also a card that a later version of the client adds. The frame,
    // the tabs, the filter and the time over each card belong to the mod.
    //
    // Python (flash_list.py) places the frame, reads the mouse for the resize and for a press
    // outside, and sends the content.
    [SWF(width="1920", height="1080", frameRate="30", backgroundColor="#000000")]
    public class ZanjuNotificationList extends AbstractView {
        // A card of the client is 288 pixels wide. The
        // native list is 302 pixels wide, with its scroll bar over the last 14. In a wider window, a
        // standard card takes the whole width and keeps its height, and its background picture fills
        // it. A custom card or a view of the client has pictures of its own in fixed places, so it
        // stays in the middle.
        private static const CARD_WIDTH:Number = 288;
        private static const LIST_EXTRA:Number = 14;
        private static const SIDE:Number = 8;
        // The mouse takes an edge also this far outside the frame, as edge_at of flash_list.py.
        private static const GRIP:Number = 5;
        private static const TITLE_HEIGHT:Number = 34;
        private static const TABS_HEIGHT:Number = 36;
        private static const OPTION_HEIGHT:Number = 26;
        private static const BAR_WIDTH:Number = 18;
        private static const BOTTOM_PADDING:Number = 6;
        // The place of the time: at the right side of the list for every card, and this far below
        // the top of its card, as the native time.
        private static const TIME_RIGHT:Number = 6;
        private static const TIME_TOP:Number = 4;
        private static const TIME_HEIGHT:Number = 18;
        // The text field of a standard card starts 45 pixels from the left, beside the icon, and ends
        // 18 pixels before the right edge. Below its text or its buttons, the client leaves 16 pixels.
        private static const TEXT_SIDE:Number = 63;
        private static const TEXT_BOTTOM:Number = 16;
        private static const BUTTONS_NAME:String = "buttonsGroup";
        // For this many frames after new cards, the list goes back to its end: the cards get their
        // final heights in the first ones.
        private static const SETTLE_FRAMES:int = 6;
        // The player read an unread card when the mouse stayed over it for this many milliseconds.
        // The dot of the card fades in this time.
        private static const READ_TIME:int = 200;
        private static const ORIGIN:Point = new Point(0, 0);

        // The names of the classes, the symbols and the events of the client.
        private static const LIST_CLASS:String = "net.wg.gui.notification.NotificationsList";
        private static const LIST_VO_CLASS:String = "net.wg.gui.notification.vo.NotificationMessagesListVO";
        private static const CARD_LINKAGE:String = "ServiceMessageIR_UI";
        private static const SCROLL_BAR_CLASS:String = "net.wg.gui.components.controls.ScrollBar";
        private static const SCROLL_BAR_LINKAGE:String = "ScrollBar";
        private static const BUTTON_CLICKED:String = "msgBtnClicked";
        private static const LINK_CLICKED:String = "msgLinkClicked";
        private static const REGISTER_VIEW:String = "notificationRegister";
        private static const UNREGISTER_VIEW:String = "notificationUnregister";
        private static const LIST_RESIZED:String = "updateSize";
        // MouseEventEx.buttonIdx of Scaleform.
        private static const RIGHT_BUTTON:int = 1;

        private static const TEXT_COLOR:uint = 0x8C8C7E;
        private static const ACTIVE_COLOR:uint = 0xE9E2BF;
        private static const TIME_COLOR:uint = 0xA3A09C;
        private static const UNREAD_COLOR:uint = 0xFF5A4A;
        private static const EDGE_COLOR:uint = 0xC9B37A;

        // The Python methods of the view. GFx puts each method into the slot with its name.
        public var onTab:Function;
        public var onOption:Function;
        public var onCloseClick:Function;
        public var onClickAction:Function;
        public var onRead:Function;
        public var onCopy:Function;
        public var registerGFNotification:Function;
        public var onReport:Function;

        private var app:*;
        private var frame:Sprite;
        private var back:Shape;
        private var catcher:Sprite;
        private var edge:Shape;
        private var titleField:TextField;
        private var closeButton:Sprite;
        private var tabs:Sprite;
        private var option:Sprite;
        private var list:*;
        private var listData:*;
        private var scrollBar:*;
        private var overlay:Sprite;
        private var stampPool:Array = [];
        // The lists of cards that the list of the client does not need after its next redraw.
        private var retired:Array = [];
        // What the mod gave to each content of a card: {text, crop}.
        private var fitted:Dictionary = new Dictionary(true);
        private var settling:int = 0;
        private var emptyField:TextField;

        private var frameX:Number = 0;
        private var frameY:Number = 0;
        private var frameWidth:Number = 360;
        private var frameHeight:Number = 620;
        // Python sends the first content from _populate, before the client calls configUI. The view
        // keeps the last content, and shows it when it is built.
        private var built:Boolean = false;
        private var lastTitle:String = "";
        private var lastTabs:Array;
        private var lastOption:Object;
        private var lastList:Object;
        private var lastEmptyText:String = "";
        // The time and the mark of each card, by the ID of the card.
        private var infos:Object = {};
        // The ID of the unread card under the mouse, or null, and the time when the mouse came.
        private var hovered:String = null;
        private var hoveredSince:int = 0;
        private var syncing:Boolean = false;
        // From a press on the window until the release.
        private var holding:Boolean = false;
        private var reported:Object = {};

        public function ZanjuNotificationList() {
            super();
        }

        override protected function configUI():void {
            super.configUI();
            mouseEnabled = false;
            mouseChildren = true;
            try {
                app = getDefinitionByName("App");
                buildFrame();
                buildList();
                built = true;
            } catch (error:Error) {
                report("build", error);
            }
            if (built) {
                layout();
                showList();
                addEventListener(Event.ENTER_FRAME, onFrame);
            }
        }

        override protected function onDispose():void {
            removeEventListener(Event.ENTER_FRAME, onFrame);
            built = false;
            try {
                var stageOfApp:Stage = app != null ? app.stage as Stage : null;
                if (stageOfApp != null) {
                    stageOfApp.removeEventListener(UNREGISTER_VIEW, onUnregisterView);
                    stageOfApp.removeEventListener(MouseEvent.MOUSE_UP, onRelease);
                }
                if (scrollBar != null) {
                    scrollBar.removeEventListener(Event.SCROLL, onScrollBar);
                    scrollBar.dispose();
                    scrollBar = null;
                }
                if (list != null) {
                    list.removeEventListener(BUTTON_CLICKED, onCardAction);
                    list.removeEventListener(LINK_CLICKED, onCardAction);
                    list.removeEventListener(REGISTER_VIEW, onRegisterView);
                    list.removeEventListener(Event.SCROLL, onListScroll);
                    list.removeEventListener(LIST_RESIZED, onListResize);
                    list.dispose();
                    list = null;
                }
                disposeRetired();
                if (listData != null) {
                    listData.dispose();
                    listData = null;
                }
            } catch (error:Error) {
                report("dispose", error);
            }
            super.onDispose();
        }

        // -- Python calls ---------------------------------------------------------------------------

        public function as_setTitle(value:String):void {
            lastTitle = value;
            if (built) {
                titleField.text = value;
            }
        }

        // The frame, in pixels of the application.
        public function as_setFrame(x:Number, y:Number, width:Number, height:Number):void {
            frameX = x;
            frameY = y;
            frameWidth = width;
            frameHeight = height;
            if (built) {
                layout();
            }
        }

        // The size of the application, for the place of the frame: "width,height".
        public function as_getStage():String {
            var current:* = app != null ? app : getDefinitionByName("App");
            return current.appWidth + "," + current.appHeight;
        }

        // The edge under the mouse, or "": it gets a line, so that the player sees the grip.
        public function as_setEdge(name:String):void {
            if (!built) {
                return;
            }
            edge.graphics.clear();
            edge.graphics.lineStyle(2, EDGE_COLOR, 0.9);
            if (name == "left" || name == "corner") {
                edge.graphics.moveTo(0, 0);
                edge.graphics.lineTo(0, frameHeight);
            }
            if (name == "top" || name == "corner") {
                edge.graphics.moveTo(0, 0);
                edge.graphics.lineTo(frameWidth, 0);
            }
        }

        // The tabs: [{id, label, count, unread, active}].
        public function as_setTabs(items:Array):void {
            lastTabs = items;
            if (built) {
                showTabs();
            }
        }

        // The filter under the tabs, {label, checked}, or null for a tab without a filter.
        public function as_setOption(value:Object):void {
            var changed:Boolean = (value != null) != (lastOption != null);
            lastOption = value;
            if (built) {
                showOption();
                if (changed) {
                    layout();
                }
            }
        }

        // The cards of the active tab, in the format of NotificationListView.as_setMessagesListS.
        // `cards` is [{id, time, marked}] for each card.
        public function as_setList(data:Object, cards:Array, emptyText:String):void {
            lastList = data;
            lastEmptyText = emptyText;
            as_setInfos(cards);
            if (built) {
                showList();
            }
        }

        // The times and the marks of the cards, when the cards stay the same. The next frame shows
        // them.
        public function as_setInfos(cards:Array):void {
            infos = {};
            for (var i:int = 0; i < cards.length; i++) {
                infos[String(cards[i].id)] = cards[i];
            }
        }

        // The cards that the list of the client made, with the class of their content and their
        // height, and the size of the list, for the log of Python.
        public function as_measure():String {
            var port:* = built ? list.viewPort : null;
            if (port == null) {
                return "not built";
            }
            var names:Array = [];
            for (var i:int = 0; i < port.numChildren; i++) {
                var card:* = port.getChildAt(i);
                var content:* = "content" in card ? card["content"] : null;
                names.push(getQualifiedClassName(content != null ? content : card).split("::").pop() + " "
                    + Math.round(card.height));
            }
            return names.length + " cards drawn: " + names.join(", ") + "; list " + list.width + "x" + list.height
                + ", scroll 0.." + list.maxVerticalScrollPosition + " at " + list.verticalScrollPosition;
        }

        // -- content --------------------------------------------------------------------------------

        private function showTabs():void {
            if (lastTabs == null) {
                return;
            }
            try {
                drawTabs(lastTabs);
            } catch (error:Error) {
                report("tabs", error);
            }
        }

        private function showList():void {
            if (lastList == null) {
                return;
            }
            try {
                var ListVO:Class = getDefinitionByName(LIST_VO_CLASS) as Class;
                if (listData != null) {
                    retired.push(listData);
                }
                listData = new ListVO(lastList);
                list.setData(listData);
                settling = SETTLE_FRAMES;
                emptyField.text = lastList.messages.length ? "" : lastEmptyText;
                placeEmptyText();
            } catch (error:Error) {
                report("list", error);
            }
        }

        private function showOption():void {
            while (option.numChildren) {
                option.removeChildAt(0);
            }
            option.graphics.clear();
            if (lastOption == null) {
                option.visible = false;
                return;
            }
            option.visible = true;
            var box:Shape = new Shape();
            box.graphics.lineStyle(1, lastOption.checked ? ACTIVE_COLOR : TEXT_COLOR, 1);
            box.graphics.beginFill(0x000000, 0.4);
            box.graphics.drawRect(0, 0, 12, 12);
            box.graphics.endFill();
            if (lastOption.checked) {
                box.graphics.lineStyle(2, ACTIVE_COLOR, 1);
                box.graphics.moveTo(2, 6);
                box.graphics.lineTo(5, 9);
                box.graphics.lineTo(10, 3);
            }
            box.x = 10;
            box.y = 6;
            var label:TextField = field("$FieldFont", 13, lastOption.checked ? ACTIVE_COLOR : TEXT_COLOR);
            label.text = lastOption.label;
            label.x = 28;
            label.y = 3;
            option.addChild(box);
            option.addChild(label);
            option.graphics.beginFill(0x000000, 0.01);
            option.graphics.drawRect(0, 0, label.x + label.width + 6, OPTION_HEIGHT);
            option.graphics.endFill();
        }

        // -- build ----------------------------------------------------------------------------------

        private function buildFrame():void {
            frame = new Sprite();
            addChild(frame);
            back = new Shape();
            frame.addChild(back);
            // The shape takes no mouse, so this sprite keeps the clicks, and it gives the wheel to
            // the list where the window is wider than the cards.
            catcher = new Sprite();
            catcher.addEventListener(MouseEvent.MOUSE_WHEEL, onWheel);
            frame.addChild(catcher);
            titleField = field("$TitleFont", 16, ACTIVE_COLOR);
            titleField.text = lastTitle;
            titleField.x = 10;
            titleField.y = 6;
            frame.addChild(titleField);
            closeButton = button("\u00D7", 18, onCloseButton);
            closeButton.y = 3;
            frame.addChild(closeButton);
            tabs = new Sprite();
            tabs.y = TITLE_HEIGHT;
            frame.addChild(tabs);
            option = new Sprite();
            option.buttonMode = true;
            option.mouseChildren = false;
            option.visible = false;
            option.y = TITLE_HEIGHT + TABS_HEIGHT;
            option.addEventListener(MouseEvent.CLICK, onOptionClick);
            frame.addChild(option);
            emptyField = field("$FieldFont", 14, TEXT_COLOR);
            frame.addChild(emptyField);
            frame.addEventListener(MouseEvent.MOUSE_DOWN, onPress, true);
        }

        private function buildList():void {
            var ListClass:Class = getDefinitionByName(LIST_CLASS) as Class;
            list = new ListClass();
            frame.addChild(list);
            list.width = room + LIST_EXTRA;
            list.height = frameHeight - TITLE_HEIGHT - TABS_HEIGHT - BOTTOM_PADDING;
            list.itemRendererClassName = CARD_LINKAGE;
            list.verticalScrollStep = 10;
            list.addEventListener(BUTTON_CLICKED, onCardAction);
            list.addEventListener(LINK_CLICKED, onCardAction);
            list.addEventListener(REGISTER_VIEW, onRegisterView);
            list.addEventListener(Event.SCROLL, onListScroll);
            list.addEventListener(LIST_RESIZED, onListResize);
            (app.stage as Stage).addEventListener(UNREGISTER_VIEW, onUnregisterView);
            (app.stage as Stage).addEventListener(MouseEvent.MOUSE_UP, onRelease);
            // The times and the line of a grip lie over the cards. They must leave the mouse to the
            // cards. In versions 0.0.28 and 0.0.29 a mask of this layer took each click and each turn
            // of the wheel over the list.
            overlay = new Sprite();
            overlay.mouseEnabled = false;
            overlay.mouseChildren = false;
            frame.addChild(overlay);
            var BarClass:Class = getDefinitionByName(SCROLL_BAR_CLASS) as Class;
            scrollBar = app.utils.classFactory.getComponent(SCROLL_BAR_LINKAGE, BarClass);
            frame.addChild(scrollBar);
            scrollBar.addEventListener(Event.SCROLL, onScrollBar);
            edge = new Shape();
            overlay.addChild(edge);
        }

        // The width for the cards: 288 in the smallest window.
        private function get room():Number {
            return frameWidth - BAR_WIDTH - 2 * SIDE;
        }

        // Fits each part to the frame.
        private function layout():void {
            frame.x = frameX;
            frame.y = frameY;
            back.graphics.clear();
            back.graphics.lineStyle(1, 0x5C5646, 1);
            back.graphics.beginFill(0x161614, 0.97);
            back.graphics.drawRect(0, 0, frameWidth, frameHeight);
            back.graphics.endFill();
            back.graphics.lineStyle();
            back.graphics.beginFill(0x24231E, 1);
            back.graphics.drawRect(1, 1, frameWidth - 1, TITLE_HEIGHT - 1);
            back.graphics.endFill();
            drawCatcher();
            closeButton.x = frameWidth - 26;
            showTabs();
            showOption();
            var listTop:Number = TITLE_HEIGHT + TABS_HEIGHT + (option.visible ? OPTION_HEIGHT : 0);
            var listHeight:Number = Math.max(40, frameHeight - listTop - BOTTOM_PADDING);
            list.x = SIDE;
            list.y = listTop;
            list.width = room + LIST_EXTRA;
            list.height = listHeight;
            scrollBar.x = frameWidth - BAR_WIDTH + 2;
            scrollBar.y = listTop;
            scrollBar.height = listHeight;
            placeEmptyText();
            edge.graphics.clear();
        }

        // The sprite under all parts of the window, which keeps each click on it. It also covers the
        // grips outside the frame. While a button is down after a press on the window, it covers the
        // whole screen: otherwise the garage gets the moves of a resize outside the frame, and it
        // turns the vehicle (18 December 2026).
        private function drawCatcher():void {
            catcher.graphics.clear();
            catcher.graphics.beginFill(0x000000, 0.01);
            if (holding) {
                catcher.graphics.drawRect(-frameX, -frameY, app.appWidth, app.appHeight);
            } else {
                catcher.graphics.drawRect(-GRIP, -GRIP, frameWidth + GRIP, frameHeight + GRIP);
            }
            catcher.graphics.endFill();
        }

        private function placeEmptyText():void {
            emptyField.x = Math.round((frameWidth - emptyField.width) / 2);
            emptyField.y = list.y + 40;
        }

        // Each tab is as wide as its name or its count, and the rest of the row is shared out.
        private function drawTabs(items:Array):void {
            while (tabs.numChildren) {
                tabs.removeChildAt(0);
            }
            var widths:Array = [];
            var used:Number = 0;
            var i:int;
            var item:Object;
            var tab:Sprite;
            for (i = 0; i < items.length; i++) {
                item = items[i];
                tab = button(item.label, 12, onTabButton);
                tab.name = item.id;
                var label:TextField = tab.getChildAt(0) as TextField;
                label.textColor = item.active ? ACTIVE_COLOR : TEXT_COLOR;
                var count:TextField = field("$FieldFont", 11, TEXT_COLOR);
                count.htmlText = item.count + (item.unread ? " <font color='#FF5A4A'>(" + item.unread + ")</font>" : "");
                count.y = 15;
                tab.addChild(count);
                widths.push(Math.max(label.width, count.width));
                used += widths[i];
                tabs.addChild(tab);
            }
            var pad:Number = Math.max(0, (frameWidth - used) / Math.max(1, items.length));
            var x:Number = 0;
            for (i = 0; i < items.length; i++) {
                item = items[i];
                tab = tabs.getChildAt(i) as Sprite;
                var cell:Number = widths[i] + pad;
                for (var j:int = 0; j < tab.numChildren; j++) {
                    tab.getChildAt(j).x = Math.round((cell - tab.getChildAt(j).width) / 2);
                }
                tab.graphics.clear();
                tab.graphics.beginFill(item.active ? 0x3A372C : 0x000000, item.active ? 1 : 0.01);
                tab.graphics.drawRect(0, 0, cell, TABS_HEIGHT - 2);
                tab.graphics.endFill();
                tab.x = x;
                x += cell;
            }
        }

        // -- the time over the cards ----------------------------------------------------------------

        // The client makes a card only while the list shows it, uses it again for other
        // notifications, and changes its height when a picture loads. So the width and the time of
        // each card follow in each frame. There are only a few cards at a time.
        private function onFrame(event:Event):void {
            try {
                var port:* = list.viewPort;
                if (port == null) {
                    return;
                }
                // First the client places its cards for this frame.
                list.validateNow();
                port.validateNow();
                disposeRetired();
                fitCards(port);
                // Then the list takes the new heights, still before the engine draws this frame.
                port.validateNow();
                list.validateNow();
                if (settling > 0) {
                    settling--;
                    list.scrollTo(list.maxVerticalScrollPosition);
                }
            } catch (error:Error) {
                report("cards", error);
            }
        }

        // The old cards are gone now. An earlier dispose broke the list: when the client draws a card
        // without its data, its code fails, and the list never draws again (18 December 2026).
        private function disposeRetired():void {
            while (retired.length) {
                retired.pop().dispose();
            }
        }

        private function fitCards(port:*):void {
            var used:int = 0;
            var under:String = null;
            var top:Number = list.y;
            var bottom:Number = list.y + list.height;
            var right:Number = SIDE + room - TIME_RIGHT;
            for (var i:int = 0; i < port.numChildren; i++) {
                var card:* = port.getChildAt(i);
                if (!card.visible || !("data" in card) || card.data == null || card.data.messageVO == null) {
                    continue;
                }
                letClicksThrough(card);
                fitCard(card);
                var id:String = String(card.data.entityID);
                var info:Object = infos[id];
                var y:Number = Math.round(overlay.globalToLocal(card.localToGlobal(ORIGIN)).y + TIME_TOP);
                if (info != null && info.marked && isUnderMouse(y - TIME_TOP, card.height)) {
                    under = id;
                }
                if (info == null || !info.time || y < top || y + TIME_HEIGHT > bottom) {
                    continue;
                }
                var stamp:Sprite = stampAt(used++);
                var text:TextField = stamp.getChildAt(0) as TextField;
                if (text.text != info.time) {
                    text.text = info.time;
                }
                stamp.x = Math.round(right - text.width);
                stamp.y = y;
                var dot:DisplayObject = stamp.getChildAt(1);
                dot.visible = Boolean(info.marked);
                dot.alpha = id == hovered ? Math.max(0, 1 - (getTimer() - hoveredSince) / READ_TIME) : 1;
                stamp.visible = true;
            }
            for (; used < stampPool.length; used++) {
                stampPool[used].visible = false;
            }
            readHovered(under);
        }

        // True when the mouse is over the visible part of a card, in the whole width of the list.
        private function isUnderMouse(cardTop:Number, cardHeight:Number):Boolean {
            var x:Number = overlay.mouseX;
            var y:Number = overlay.mouseY;
            return x >= SIDE && x <= SIDE + room && y >= Math.max(cardTop, list.y)
                && y < Math.min(cardTop + cardHeight, list.y + list.height);
        }

        // The mouse is over an unread card, or over none (null). The player chose on 20 December 2026
        // that a short stay on a card makes it read (READ_TIME), and so does the next tab. The time is
        // long enough that a move across the list reads nothing.
        private function readHovered(id:String):void {
            if (id != hovered) {
                hovered = id;
                hoveredSince = getTimer();
            } else if (id != null && getTimer() - hoveredSince >= READ_TIME) {
                infos[id].marked = false;
                hovered = null;
                if (onRead != null) {
                    onRead(Number(id));
                }
            }
        }

        private function isStandard(message:*):Boolean {
            return !message.linkage && !message.gfViewName;
        }

        // Places a card in the width of the list. A standard card gets a wider text field, and the
        // client then lays it out again (onContentLayout).
        private function fitCard(card:*):void {
            var message:* = card.data.messageVO;
            var x:Number = isStandard(message) ? 0 : Math.round((room - CARD_WIDTH) / 2);
            if (card.x != x) {
                card.x = x;
            }
            if (!isStandard(message)) {
                return;
            }
            var content:* = card.content;
            var state:Object = fitted[content];
            if (state == null) {
                state = fitted[content] = { text: 0, crop: null };
                // Before the listener of the card, which tells the list about the new height.
                content.addEventListener(Event.RESIZE, onContentLayout, false, 1000);
            }
            var textWidth:Number = room - TEXT_SIDE;
            if (state.text != textWidth) {
                state.text = textWidth;
                content.textField.width = textWidth;
                content.invalidateLayout();
                content.validateNow();
            }
            // The client sends its event only when its own size of the card changes, so the mod also
            // compares the size in each frame.
            var base:* = content.background;
            if (Math.abs(base.width - room) > 1 || Math.abs(base.height - heightOf(content, message)) > 1) {
                content.dispatchEvent(new Event(Event.RESIZE));
            }
            if (message.bgIcon) {
                fitPicture(content, state);
            }
            // The crop takes the mouse, so it follows the size of the card also when the card has no
            // picture now.
            var crop:Shape = state.crop as Shape;
            if (crop != null && (Math.abs(crop.width - room) > 1 || Math.abs(crop.height - content.height) > 1)) {
                crop.graphics.clear();
                crop.graphics.beginFill(0x000000, 1);
                crop.graphics.drawRect(0, 0, room, content.height);
                crop.graphics.endFill();
            }
            // The card of a special offer has a pattern instead of a picture. The client fits it to its
            // own size of the card: too narrow in a wide window, and too tall for a short text.
            var pattern:* = content.bmpFill;
            var inset:Number = 2 * pattern.y;
            if (pattern.visible && (Math.abs(pattern.widthFill - (room - inset)) > 1
                    || Math.abs(pattern.heightFill - (content.height - inset)) > 1)) {
                pattern.setSize(room - inset, content.height - inset);
            }
        }

        // The client laid out a standard card. The list measures the card after this event, so the card
        // gets its size here.
        private function onContentLayout(event:Event):void {
            try {
                var content:* = event.currentTarget;
                var message:* = content.data != null ? content.data.messageVO : null;
                if (message != null && isStandard(message)) {
                    content.background.width = room;
                    content.background.height = heightOf(content, message);
                }
            } catch (error:Error) {
                report("card layout", error);
            }
        }

        // The height of a standard card: its content, and at least the height that the native card
        // gives to its picture. The client takes the current height of some pictures, such as the one
        // of a Battle Pass stage, so a wide window made those cards taller (20 December 2026). Here
        // the picture counts with the height of its file. The client also makes each card at least 80
        // pixels tall, which leaves an empty space under a short text. The mod drops that minimum.
        private function heightOf(content:*, message:*):Number {
            var last:* = content.getChildByName(BUTTONS_NAME) || content.textField;
            var height:Number = Math.round(last.y + last.height + TEXT_BOTTOM);
            if (!message.bgIcon) {
                return height;
            }
            return Math.max(height, message.bgIconSizeAuto ? content.bgIcon.bitmapHeight : message.bgIconHeight);
        }

        // The background picture fills the width of the card and keeps its ratio. A picture that is
        // taller than its card shows its middle, and loses as much at the top as at the bottom. The
        // client cuts a picture with the next card, which lies over it. A larger picture could reach
        // past that card, so it gets a crop.
        private function fitPicture(content:*, state:Object):void {
            var picture:* = content.bgIcon;
            if (picture == null || !(picture.bitmapWidth > 0)) {
                return;
            }
            var scale:Number = room / picture.bitmapWidth;
            if (Math.abs(picture.scaleX - scale) > 0.001) {
                picture.scaleX = scale;
                picture.scaleY = scale;
                picture.smoothing = true;
            }
            picture.y = Math.round(Math.min(0, (content.height - picture.bitmapHeight * scale) / 2));
            if (state.crop == null) {
                state.crop = new Shape();
                // At the bottom of the card, so that it takes no mouse from the text and the buttons.
                content.addChildAt(state.crop, 0);
                picture.mask = state.crop;
            }
        }

        // A time with the dot of an unread notification before it.
        private function stampAt(index:int):Sprite {
            if (index >= stampPool.length) {
                var stamp:Sprite = new Sprite();
                stamp.addChild(field("$FieldFont", 13, TIME_COLOR));
                var dot:Shape = new Shape();
                dot.graphics.beginFill(UNREAD_COLOR, 1);
                dot.graphics.drawCircle(-5, 10, 3);
                dot.graphics.endFill();
                stamp.addChild(dot);
                stampPool.push(stamp);
                overlay.addChildAt(stamp, 0);
            }
            return stampPool[index];
        }

        // The background picture of some cards reaches over the card before it, for example 52
        // pixels above a collection. There it took the mouse from the button of that card.
        private function letClicksThrough(card:*):void {
            var content:* = "content" in card ? card["content"] : null;
            if (content == null || !("bgIcon" in content)) {
                return;
            }
            var picture:* = content["bgIcon"];
            if (picture != null && picture.mouseEnabled) {
                picture.mouseEnabled = false;
                picture.mouseChildren = false;
            }
        }

        // -- events ---------------------------------------------------------------------------------

        private function onTabButton(event:MouseEvent):void {
            if (onTab != null) {
                onTab((event.currentTarget as Sprite).name);
            }
        }

        private function onOptionClick(event:MouseEvent):void {
            if (onOption != null) {
                onOption();
            }
        }

        private function onCloseButton(event:MouseEvent):void {
            if (onCloseClick != null) {
                onCloseClick();
            }
        }

        // A press on the window holds the mouse until the release. The right mouse button copies the
        // selected text of a card.
        private function onPress(event:MouseEvent):void {
            if (!holding) {
                holding = true;
                drawCatcher();
            }
            var press:Object = event;
            if (!("buttonIdx" in press) || press.buttonIdx != RIGHT_BUTTON || onCopy == null || stage == null) {
                return;
            }
            var text:TextField = stage.focus as TextField;
            if (text != null && text.selectionBeginIndex != text.selectionEndIndex) {
                onCopy(text.text.substring(text.selectionBeginIndex, text.selectionEndIndex));
            }
        }

        private function onRelease(event:MouseEvent):void {
            if (holding) {
                holding = false;
                drawCatcher();
            }
        }

        private function onCardAction(event:Event):void {
            event.stopImmediatePropagation();
            var card:Object = event;
            if (onClickAction != null) {
                onClickAction(card.typeID, card.entityID, card.action);
            }
        }

        // A card with a Gameface view of the client: Python puts the view in, as for the native list.
        private function onRegisterView(event:Event):void {
            event.stopImmediatePropagation();
            var view:Object = event;
            if (registerGFNotification != null && !isFlashComponentRegisteredS(view.alias)) {
                registerGFNotification(view.injectInstance, view.alias, view.gfViewName, false, view.linkageData);
            }
        }

        private function onUnregisterView(event:Event):void {
            var view:Object = event;
            if (isFlashComponentRegisteredS(view.alias)) {
                unregisterFlashComponentS(view.alias);
            }
        }

        private function onWheel(event:MouseEvent):void {
            var target:Number = list.verticalScrollPosition - event.delta * list.verticalScrollStep;
            list.scrollTo(Math.max(0, Math.min(list.maxVerticalScrollPosition, target)));
        }

        private function onListScroll(event:Event):void {
            syncScrollBar(true);
        }

        private function onListResize(event:Event):void {
            syncScrollBar(false);
        }

        private function syncScrollBar(withPosition:Boolean):void {
            syncing = true;
            scrollBar.setScrollProperties(list.height, 0, list.maxVerticalScrollPosition, list.verticalScrollStep);
            if (withPosition) {
                scrollBar.position = list.verticalScrollPosition;
            }
            syncing = false;
        }

        private function onScrollBar(event:Event):void {
            if (!syncing) {
                list.scrollTo(scrollBar.position);
            }
        }

        // -- helpers --------------------------------------------------------------------------------

        private function field(font:String, size:int, color:uint):TextField {
            var text:TextField = new TextField();
            text.defaultTextFormat = new TextFormat(font, size, color);
            text.autoSize = TextFieldAutoSize.LEFT;
            text.selectable = false;
            text.mouseEnabled = false;
            return text;
        }

        // A sprite that takes the clicks, with a text as its first child.
        private function button(text:String, size:int, onClick:Function):Sprite {
            var node:Sprite = new Sprite();
            var label:TextField = field("$FieldFont", size, TEXT_COLOR);
            label.text = text;
            node.addChild(label);
            node.graphics.beginFill(0x000000, 0.01);
            node.graphics.drawRect(0, 0, 24, 24);
            node.graphics.endFill();
            node.buttonMode = true;
            node.mouseChildren = false;
            node.addEventListener(MouseEvent.CLICK, onClick);
            return node;
        }

        private function report(what:String, error:Error):void {
            if (reported[what] == null) {
                reported[what] = true;
                if (onReport != null) {
                    onReport(what + ": " + error.message);
                }
            }
        }
    }
}
