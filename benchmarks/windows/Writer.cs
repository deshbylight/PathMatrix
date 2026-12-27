// Intentionally pass a UTF-8 byte sequence to the Windows ANSI decoder.
// This synthetic example models a failure mode. It is not tar or FFmpeg.
using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;

class Writer {
    [DllImport("kernel32.dll")]
    static extern uint GetACP();

    [DllImport("kernel32.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    static extern int MultiByteToWideChar(uint page, uint flags, byte[] input, int length,
                                         [Out] char[] output, int capacity);

    static int Main(string[] args) {
        if (args.Length != 1) return 2;
        if (args[0] == "--acp") {
            Console.WriteLine(GetACP());
            return 0;
        }
        byte[] raw = Encoding.UTF8.GetBytes(args[0]);
        char[] result = new char[raw.Length];
        int n = MultiByteToWideChar(0, 0, raw, raw.Length, result, result.Length);
        if (n == 0) return 3;
        string decoded = new string(result, 0, n);
        if (Path.GetFileName(decoded) != decoded || !decoded.EndsWith(".txt") || decoded.Contains(":"))
            return 4;
        byte[] data = Encoding.ASCII.GetBytes("PathMatrix sample\n");
        using (var stream = new FileStream(decoded, FileMode.CreateNew, FileAccess.Write)) {
            stream.Write(data, 0, data.Length);
        }
        return 0;
    }
}
