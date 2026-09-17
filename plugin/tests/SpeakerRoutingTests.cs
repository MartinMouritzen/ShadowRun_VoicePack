using System;
using System.Collections.Generic;
using SRRVoices;
class SpeakerRoutingTests
{
    static Dictionary<string,string[]> pack = new Dictionary<string,string[]>();
    static bool Lookup(string key, out string[] clips) { return pack.TryGetValue(key, out clips); }
    static void Expect(string actor, string name, string expected)
    {
        string key; string[] clips;
        bool found=SpeakerRouting.TryQualified("bark_alarm",actor,name,Lookup,out key,out clips);
        if (found != (expected != null) || key != expected) throw new Exception("Wrong identity route: "+actor+" -> "+key);
        if (found && clips[0] != expected) throw new Exception("Wrong recording selected");
    }
    static void Main()
    {
        foreach(string key in new[]{"bark_alarm@woman-id","bark_alarm@troll-id","bark_alarm@securityenforcer","bark_alarm@gobbet"}) pack[key]=new[]{key};
        Expect("woman-id","securityenforcer","bark_alarm@woman-id");
        Expect("troll-id","securityenforcer","bark_alarm@troll-id");
        Expect("gobbet-new-scene","gobbet","bark_alarm@gobbet");
        Expect(null,"securityenforcer","bark_alarm@securityenforcer");
        pack.Remove("bark_alarm@securityenforcer");
        Expect("unreviewed-actor","securityenforcer",null);
        Expect(null,null,null);
        Console.WriteLine("6 speaker routing tests passed: identical labels select distinct actors; party names remain compatible; missing actors do not receive another person’s recording.");
    }
}
