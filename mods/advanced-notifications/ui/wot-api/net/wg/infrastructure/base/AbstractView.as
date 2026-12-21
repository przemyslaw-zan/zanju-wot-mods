package net.wg.infrastructure.base {
    import flash.display.MovieClip;

    // A compile-time stub of the AbstractView of the client. At runtime the class of the client
    // runs, because the client loads the SWF of a mod into its own application domain.
    public class AbstractView extends MovieClip {
        public function AbstractView() {
            super();
        }

        protected function configUI():void {
        }

        protected function onDispose():void {
        }

        protected function nextFrameAfterPopulateHandler():void {
        }

        public function isFlashComponentRegisteredS(alias:String):Boolean {
            return false;
        }

        public function unregisterFlashComponentS(alias:String):void {
        }
    }
}
