using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;

class LauncherProbe
{
    static int Main(string[] args)
    {
        File.WriteAllLines(Environment.GetEnvironmentVariable("LUDO_RETROBAT_PROBE"),
            new[] { Directory.GetCurrentDirectory() }.Concat(args)
                .Select(s => Convert.ToBase64String(Encoding.UTF8.GetBytes(s))),
            new UTF8Encoding(false));
        Console.WriteLine(new string('x', 200000));
        Console.WriteLine("fixture diagnostic");
        Thread.Sleep(100);
        return 0;
    }
}
