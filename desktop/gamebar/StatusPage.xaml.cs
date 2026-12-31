using System;
using System.Threading.Tasks;
using Windows.UI.Xaml;
using Windows.UI.Xaml.Controls;

namespace Ludo.GameBar
{
    public sealed partial class StatusPage : Page
    {
        private readonly DispatcherTimer timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(2) };
        private DesktopStatus current = DesktopStatus.Offline;
        private bool busy;

        public StatusPage()
        {
            InitializeComponent();
            timer.Tick += async (sender, e) => await RefreshAsync();
        }

        private async void OnLoaded(object sender, RoutedEventArgs e)
        {
            Window.Current.VisibilityChanged += OnVisibilityChanged;
            timer.Start();
            await RefreshAsync();
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            Window.Current.VisibilityChanged -= OnVisibilityChanged;
            timer.Stop();
        }

        private async void OnVisibilityChanged(object sender, Windows.UI.Core.VisibilityChangedEventArgs e)
        {
            if (!e.Visible)
            {
                timer.Stop();
                return;
            }
            timer.Start();
            await RefreshAsync();
        }

        private async Task RefreshAsync()
        {
            if (busy) return;
            busy = true;
            try
            {
                current = await DesktopStatus.ReadAsync();
                if (!timer.IsEnabled) return;
                StatusTitle.Text = current.Title;
                StatusDetail.Text = current.Detail;
                var online = current.Session != null;
                bool focus = online && !ShowDesktop.IsEnabled;
                ShowDesktop.IsEnabled = online;
                if (focus) ShowDesktop.Focus(FocusState.Programmatic);
            }
            finally
            {
                busy = false;
            }
        }

        private async void OnShowDesktop(object sender, RoutedEventArgs e)
        {
            if (busy || current.Session == null) return;
            busy = true;
            try
            {
                if (!await DesktopStatus.RequestShowAsync(current.Session))
                {
                    ShowDesktop.IsEnabled = false;
                    StatusTitle.Text = "Desktop unavailable";
                    StatusDetail.Text = "Check that Ludo Desktop is still running.";
                }
            }
            finally
            {
                busy = false;
            }
        }
    }
}
