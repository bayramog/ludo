using System;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Windows.Data.Json;
using Windows.Storage;
using Windows.Storage.Streams;

namespace Ludo.GameBar
{
    internal sealed class DesktopStatus
    {
        public static readonly DesktopStatus Offline = new DesktopStatus(null, "Desktop offline",
            "Start Ludo Desktop to see your sync status.");

        public string Session { get; }
        public string Title { get; }
        public string Detail { get; }

        private DesktopStatus(string session, string title, string detail)
        {
            Session = session;
            Title = title;
            Detail = detail;
        }

        public static async Task<DesktopStatus> ReadAsync()
        {
            try
            {
                var file = await ApplicationData.Current.LocalFolder.GetFileAsync("ludo-status.json");
                using (var stream = await file.OpenReadAsync())
                using (var reader = new DataReader(stream))
                {
                    if (stream.Size == 0 || stream.Size > 1024) return Offline;
                    uint size = (uint)stream.Size;
                    if (await reader.LoadAsync(size) != size) return Offline;
                    return Parse(reader.ReadString(size), DateTimeOffset.UtcNow.ToUnixTimeMilliseconds());
                }
            }
            catch (Exception)
            {
                // Missing, unreadable or partially replaced status cannot authorize a show request.
                return Offline;
            }
        }

        internal static DesktopStatus Parse(string json, long now)
        {
            if (!JsonObject.TryParse(json, out var data) || data.Count != 4 ||
                data.GetNamedNumber("version", 0) != 1) return Offline;

            var session = data.GetNamedString("session", "");
            var updated = data.GetNamedNumber("updatedAt", 0);
            if (!Regex.IsMatch(session, @"\A[0-9a-f]{32}\z") ||
                updated <= 0 || updated != Math.Truncate(updated) ||
                updated > now || now - updated > 15000) return Offline;

            switch (data.GetNamedString("state", ""))
            {
                case "ready":
                    return new DesktopStatus(session, "Ready", "Ludo Desktop is running.");
                case "playing":
                    return new DesktopStatus(session, "Game running", "Ludo is watching the emulator.");
                case "syncing":
                    return new DesktopStatus(session, "Syncing", "Ludo is checking your saves.");
                case "conflict":
                    return new DesktopStatus(session, "Save conflict", "Choose which save to keep in Ludo Desktop.");
                case "error":
                    return new DesktopStatus(session, "Sync error", "Open Ludo Desktop to review the error.");
                case "paused":
                    return new DesktopStatus(session, "Sync paused", "Check sync settings in Ludo Desktop.");
                default:
                    return Offline;
            }
        }

        public static async Task<bool> RequestShowAsync(string displayedSession)
        {
            if (displayedSession == null || (await ReadAsync()).Session != displayedSession)
                return false;

            try
            {
                var file = await ApplicationData.Current.LocalFolder.CreateFileAsync(
                    "ludo-show.txt", CreationCollisionOption.ReplaceExisting);
                await FileIO.WriteBytesAsync(file, Encoding.ASCII.GetBytes(displayedSession));
                return true;
            }
            catch (Exception)
            {
                return false;
            }
        }
    }
}
