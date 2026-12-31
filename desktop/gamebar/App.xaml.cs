using Microsoft.Gaming.XboxGameBar;
using Windows.ApplicationModel.Activation;
using Windows.UI.Xaml;
using Windows.UI.Xaml.Controls;

namespace Ludo.GameBar
{
    sealed partial class App : Application
    {
        // Keep the SDK communication channel alive for the lifetime of the widget.
        private XboxGameBarWidget widget;

        public App()
        {
            InitializeComponent();
        }

        protected override void OnActivated(IActivatedEventArgs args)
        {
            if (args.Kind != ActivationKind.Protocol ||
                !(args is IProtocolActivatedEventArgs protocol) ||
                protocol.Uri.Scheme != "ms-gamebarwidget" ||
                !(args is XboxGameBarWidgetActivatedEventArgs activation) ||
                activation.AppExtensionId != "Ludo" || !activation.IsLaunchActivation)
                return;

            var window = Window.Current;
            var frame = new Frame();
            window.Content = frame;
            widget = new XboxGameBarWidget(activation, window.CoreWindow, frame);
            window.Closed += (sender, e) => widget = null;
            frame.Navigate(typeof(StatusPage), widget);
            window.Activate();
        }
    }
}
