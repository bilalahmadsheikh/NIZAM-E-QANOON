using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

namespace NizamEQanoon.Unity
{
    public interface ICourtroomBackend
    {
        string CaseId { get; }
        string UserSide { get; }
        IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure);
        IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure);
        IEnumerator GetAuthority(string authorityId, Action<AuthorityInfo> success, Action<string> failure);
        IEnumerator GetScorecard(RespondRequest body, Action<Scorecard> success, Action<string> failure);
        IEnumerator GetPracticeHistory(Action<PracticeHistory> success, Action<string> failure);
    }

    public interface ITrialBackend
    {
        IEnumerator CreateTrial(TrialSetup setup, Action<TrialState> success, Action<string> failure);
        IEnumerator LoadTrial(string sessionId, Action<TrialState> success, Action<string> failure);
        IEnumerator SubmitTrialAction(string sessionId, TrialAction action, Action<TrialState> success, Action<string> failure);
        IEnumerator GetHints(string sessionId, bool strategy, Action<HintSheetData> success, Action<string> failure);
        IEnumerator GetLaw(string reference, Action<LawCardData> success, Action<string> failure);
    }

    /// <summary>What the player chose on the case menu before the hearing (D-429): whose part, how long, how hard.</summary>
    [Serializable]
    public sealed class TrialSetup
    {
        public const string RoleKey = "NizamEQanoon.Role", LengthKey = "NizamEQanoon.Length";
        public static readonly string[] Roles = { "defence", "prosecution", "judge" }, Lengths = { "short", "medium", "long" };
        public string difficulty = "medium", role = "defence", length = "short", case_id = TrialCases.First;
        public static string SelectedRole => Known(PlayerPrefs.GetString(RoleKey, Roles[0]), Roles);
        public static string SelectedLength => Known(PlayerPrefs.GetString(LengthKey, Lengths[0]), Lengths);
        public static TrialSetup Selected() => new TrialSetup { difficulty = CourtroomPresentation.SelectedDifficulty, role = SelectedRole, length = SelectedLength, case_id = TrialCases.Selected.id };
        private static string Known(string value, string[] all) => Array.IndexOf(all, value) >= 0 ? value : all[0];
    }

    /// <summary>The trial chosen on the menu (D-466). It is kept as the service described it, so the menu, the people and the guide
    /// are that case's before the service answers. Each case keeps its own saved hearing: choosing another never loses one.</summary>
    public static class TrialCases
    {
        public const string Key = "NizamEQanoon.TrialCase", First = "ahmed_appeal", Session = "NizamEQanoon.TrialSession";
        private static readonly TrialCaseInfo builtIn = new TrialCaseInfo
        {
            id = First, title = "The State v. Ahmed Khan", about = "Murder, Lahore. No one saw the stabbing: the case is a chain of circumstances and one identification in the dark.", accused = "Ahmed Khan",
            lengths = new[] { new TrialLengthLine { id = "short", line = "One witness: the neighbour at the gate." }, new TrialLengthLine { id = "medium", line = "The neighbour and the investigating officer." }, new TrialLengthLine { id = "long", line = "Four witnesses, the doctor and the brother too." } },
            charge = new TrialCharge { id = "PPC-302", label = "302(b) PPC" },
            guide = new TrialGuide { leans_on = "one identification", ask_about = "the identification", exhibit_point = "a call record that covers a wide area proves less than it seems to" }
        };
        private static string read; private static TrialCaseInfo chosen;
        public static TrialCaseInfo Selected
        {
            get
            {
                var kept = PlayerPrefs.GetString(Key, string.Empty);
                if (chosen != null && kept == read) return chosen;
                read = kept; chosen = builtIn;
                if (kept.Length == 0) return chosen;
                try { var info = JsonUtility.FromJson<TrialCaseInfo>(kept); if (Playable(info)) chosen = info; }
                catch (ArgumentException) { } // not a case: the built-in one is heard
                return chosen;
            }
        }
        public static bool Playable(TrialCaseInfo info) => info != null && !string.IsNullOrEmpty(info.id) && !string.IsNullOrEmpty(info.title);
        public static void Choose(TrialCaseInfo info) { if (!Playable(info)) return; PlayerPrefs.SetString(Key, JsonUtility.ToJson(info)); PlayerPrefs.Save(); }
        /// <summary>Where this case's saved hearing is kept. The first case's keys are the ones a device already holds.</summary>
        public static string SessionKey => Of(Session);
        public static string SetupKey => Of("NizamEQanoon.TrialSessionSetup");
        private static string Of(string key) => Selected.id == First ? key : key + "." + Selected.id;
    }

    /// <summary>What the court speaks (D-435): Urdu and English mixed, as Pakistani courts do, unless the player asks for one of them.</summary>
    public static class CourtLanguage
    {
        public const string Key = "NizamEQanoon.CourtLanguage";
        public static readonly string[] Codes = { "mixed", "ur", "en" }, Names = { "BILINGUAL", "URDU", "ENGLISH" };
        public static int Index { get => Mathf.Max(0, Array.IndexOf(Codes, PlayerPrefs.GetString(Key, Codes[0]))); set { PlayerPrefs.SetString(Key, Codes[value]); PlayerPrefs.Save(); Changed?.Invoke(); } }
        public static string Selected => Codes[Index];
        public static event Action Changed;
        /// <summary>Every request about a hearing says which language to answer in; the hearing itself does not depend on it.</summary>
        public static void On(UnityWebRequest request) => request.SetRequestHeader("X-Court-Language", Selected);
    }

    /// <summary>This device's own key (D-467): made here once, kept here, and sent with every request, so the service shows a player
    /// their own hearings, diaries and practice cases and nobody else's. It names nobody, and the service keeps only its hash.</summary>
    public static class CourtDevice
    {
        private const string PrefsKey = "NizamEQanoon.DeviceKey";
        private static string key;
        /// <summary>The key as one server sees it. Any app on the phone can open this one with a server address of its own, so each
        /// server is given a different key: what one is told opens nothing at another. Machines on this network count as one.</summary>
        public static string KeyFor(string address)
        {
            var at = new Uri(address); var host = at.Host;
            var near = at.IsLoopback || System.Net.IPAddress.TryParse(host, out var ip) && ip.GetAddressBytes() is var b && b.Length == 4 && (b[0] == 10 || b[0] == 172 && b[1] >= 16 && b[1] <= 31 || b[0] == 192 && b[1] == 168);
            using (var hash = new System.Security.Cryptography.HMACSHA256(Encoding.ASCII.GetBytes(Key)))
                return Hex(hash.ComputeHash(Encoding.UTF8.GetBytes(near ? "near" : host.ToLowerInvariant())));
        }
        private static string Hex(byte[] bytes) => BitConverter.ToString(bytes).Replace("-", string.Empty).ToLowerInvariant();
        private static string Key
        {
            get
            {
                if (key != null) return key;
                var kept = PlayerPrefs.GetString(PrefsKey, string.Empty);
                if (kept.Length == 64) return key = kept;
                var bytes = new byte[32];
                using (var random = System.Security.Cryptography.RandomNumberGenerator.Create()) random.GetBytes(bytes);
                key = Hex(bytes);
                PlayerPrefs.SetString(PrefsKey, key); PlayerPrefs.Save();
                return key;
            }
        }
        public static UnityWebRequest Mine(UnityWebRequest request) { request.SetRequestHeader("X-Nomosphere-Device", KeyFor(request.url)); return request; }
    }

    public sealed class BackendClient : ICourtroomBackend, ITrialBackend, ICaseDiaryBackend, ICaseLibraryBackend
    {
        public const string HearingModePrefsKey = "NizamEQanoon.HearingMode";
        public const string CasePrefsKey = "NizamEQanoon.CaseId";
        public const string DefaultCaseId = "ahmed_appeal";
        private readonly string baseUrl;
        public string CaseId { get; }
        public string UserSide { get; }
        public bool TrialMode { get; }

        public BackendClient()
        {
            var configAsset = Resources.Load<TextAsset>("BackendConfig");
            var config = configAsset == null ? new BackendConfig() : JsonUtility.FromJson<BackendConfig>(configAsset.text);
            baseUrl = (LaunchSettings.BackendUrl ?? config.baseUrl).TrimEnd('/');   // env > the Nizam app's launch (D-421) > config
            UserSide = (Environment.GetEnvironmentVariable("NQ_UNITY_USER_SIDE") ?? config.userSide ?? "appellant").ToLowerInvariant();
            if (UserSide != "appellant" && UserSide != "state") UserSide = "appellant";
            // Precedence: environment (developer/CI) > the player's choice on the case menu > BackendConfig.
            var chosen = PlayerPrefs.HasKey(HearingModePrefsKey) ? PlayerPrefs.GetString(HearingModePrefsKey) : null;
            TrialMode = !string.Equals(Environment.GetEnvironmentVariable("NQ_UNITY_MODE") ?? chosen ?? config.mode, "appellate", StringComparison.OrdinalIgnoreCase);
            // Trial practice examines the built-in case's witness; an appeal hearing may be argued on any case, chosen on the case
            // menu (environment > the player's choice > BackendConfig).
            var configured = string.IsNullOrWhiteSpace(config.caseId) ? DefaultCaseId : config.caseId;
            var pickedCase = PlayerPrefs.HasKey(CasePrefsKey) ? PlayerPrefs.GetString(CasePrefsKey) : null;
            CaseId = TrialMode ? configured : FirstNonEmpty(Environment.GetEnvironmentVariable("NQ_UNITY_CASE"), pickedCase, configured);
            Debug.Log($"Courtroom API configured for {baseUrl}, case {CaseId}, side {UserSide}, mode {(TrialMode ? "trial" : "appellate")}.");
        }

        public IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure)
        {
            using (var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/cases/{CaseId}")))
            {
                Debug.Log($"Courtroom API GET {request.url}");
                request.timeout = 90;
                yield return request.SendWebRequest();
                if (request.responseCode == 404 && CaseId != DefaultCaseId) { failure("This practice case no longer exists. Choose another case from the case menu."); yield break; }
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<CaseSummary>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid case response: {exception.Message}"); }
            }
        }

        public IEnumerator GetAuthority(string authorityId, Action<AuthorityInfo> success, Action<string> failure)
        {
            using (var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/cases/{CaseId}/authorities/{UnityWebRequest.EscapeURL(authorityId)}")))
            {
                request.timeout = 90;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<AuthorityInfo>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid authority response: {exception.Message}"); }
            }
        }

        public IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure)
        {
            var request = CourtDevice.Mine(new UnityWebRequest($"{baseUrl}/session/respond", UnityWebRequest.kHttpVerbPOST));
            request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(body)));
            request.downloadHandler = new DownloadHandlerBuffer();
            request.SetRequestHeader("Content-Type", "application/json");
            Debug.Log($"Courtroom API POST {request.url} ({body.round}, {body.prompt_version})");
            request.timeout = 90;
                yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success)
            {
                failure(ErrorDetail(request));
            }
            else
            {
                try { success(JsonUtility.FromJson<AgentReply>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid courtroom response: {exception.Message}"); }
            }
            request.Dispose();
        }

        public IEnumerator CreateTrial(TrialSetup setup, Action<TrialState> success, Action<string> failure)
        {
            yield return SendTrial($"{baseUrl}/sessions", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(setup ?? new TrialSetup()), success, failure);
        }

        /// <summary>What the law allows the player now, from the case's own notes; with strategy, the adviser's plan (D-429).</summary>
        public IEnumerator GetHints(string sessionId, bool strategy, Action<HintSheetData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/sessions/{sessionId}/{(strategy ? "strategy" : "hints")}", strategy ? UnityWebRequest.kHttpVerbPOST : UnityWebRequest.kHttpVerbGET, strategy ? "{}" : null, strategy ? 90 : 15, success, failure, null);

        /// <summary>A law counsel named that the case file does not hold, read from the corpus (D-429).</summary>
        public IEnumerator GetLaw(string reference, Action<LawCardData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/sessions/law?ref={UnityWebRequest.EscapeURL(reference)}", UnityWebRequest.kHttpVerbGET, null, 15, success, failure, null);

        public IEnumerator GetScorecard(RespondRequest body, Action<Scorecard> success, Action<string> failure)
        {
            using var request = CourtDevice.Mine(new UnityWebRequest($"{baseUrl}/session/scorecard", UnityWebRequest.kHttpVerbPOST));
            request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(body)));
            request.downloadHandler = new DownloadHandlerBuffer();
            request.SetRequestHeader("Content-Type", "application/json");
            request.timeout = 90;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            try { success(JsonUtility.FromJson<Scorecard>(request.downloadHandler.text)); }
            catch (Exception exception) { failure($"Invalid scorecard: {exception.Message}"); }
        }

        public IEnumerator CheckReady(Action<bool> completed)
        {
            using var request = UnityWebRequest.Get($"{baseUrl}/health");
            request.timeout = 8;
            yield return request.SendWebRequest();
            completed(request.result == UnityWebRequest.Result.Success);
        }

        public IEnumerator GetPracticeHistory(Action<PracticeHistory> success, Action<string> failure)
        {
            using var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/sessions/history"));
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            try { success(JsonUtility.FromJson<PracticeHistory>(request.downloadHandler.text)); }
            catch (Exception exception) { failure(exception.Message); }
        }

        /// <summary>The trial's prologue and opening of court (D-412), before any session exists.</summary>
        public IEnumerator GetTrialStory(Action<TrialStory> success, Action<string> failure)
        {
            using var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/sessions/story?role={TrialSetup.SelectedRole}&case={UnityWebRequest.EscapeURL(TrialCases.Selected.id)}")); CourtLanguage.On(request);
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            try { success(JsonUtility.FromJson<TrialStory>(request.downloadHandler.text)); }
            catch (Exception exception) { failure($"Invalid story: {exception.Message}"); }
        }

        /// <summary>The trials there are to choose from (D-466).</summary>
        public IEnumerator ListTrialCases(Action<TrialCaseInfo[]> success, Action<string> failure)
        {
            using var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/sessions/cases"));
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            TrialCaseInfo[] cases = null;
            try { cases = JsonUtility.FromJson<TrialCaseList>(request.downloadHandler.text)?.cases; }
            catch (Exception exception) { failure(exception.Message); yield break; }
            success(Array.FindAll(cases ?? Array.Empty<TrialCaseInfo>(), TrialCases.Playable));
        }

        public IEnumerator LoadTrial(string sessionId, Action<TrialState> success, Action<string> failure)
        {
            using (var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/sessions/{sessionId}")))
            {
                CourtLanguage.On(request);
                request.timeout = 90;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<TrialState>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid trial response: {exception.Message}"); }
            }
        }

        public IEnumerator SubmitTrialAction(string sessionId, TrialAction action, Action<TrialState> success, Action<string> failure)
        {
            yield return SendTrial($"{baseUrl}/sessions/{sessionId}/actions", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(action), success, failure);
        }

        private IEnumerator SendTrial(string url, string method, string body, Action<TrialState> success, Action<string> failure)
        {
            using (var request = CourtDevice.Mine(new UnityWebRequest(url, method)))
            {
                request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(body)); request.downloadHandler = new DownloadHandlerBuffer(); request.SetRequestHeader("Content-Type", "application/json"); CourtLanguage.On(request);
                request.timeout = 90;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<TrialState>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid trial response: {exception.Message}"); }
            }
        }

        // ---- case diary ------------------------------------------------------------------------------------------------
        // A diary turn waits for the judge's reply, which on a CPU-bound local model can take several minutes.
        private const int DiaryTurnTimeoutSeconds = 1800;

        public IEnumerator CreateDiary(string userSide, Action<CaseDiaryData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/diaries", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(new CreateDiaryBody { user_side = userSide, case_id = CaseId }), 30, success, failure, null);

        // ---- case library ------------------------------------------------------------------------------------------
        public string BuilderUrl => $"{baseUrl}/builder#k={CourtDevice.KeyFor(baseUrl)}"; // after the #: the browser keeps it and sends it to no one but this service

        public IEnumerator ListCases(Action<CaseListingData[]> success, Action<string> failure)
        {
            using (var request = CourtDevice.Mine(UnityWebRequest.Get($"{baseUrl}/cases")))
            {
                request.timeout = 30;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                CaseListingData[] cases;
                try { cases = ParseCaseList(request.downloadHandler.text); }
                catch (Exception exception) { failure($"Invalid case list: {exception.Message}"); yield break; }
                success(cases);
            }
        }

        /// <summary>JsonUtility cannot read a top-level JSON array, so the list is wrapped first.</summary>
        public static CaseListingData[] ParseCaseList(string json) => JsonUtility.FromJson<CaseListingList>("{\"items\":" + json + "}").items ?? Array.Empty<CaseListingData>();

        private static string FirstNonEmpty(params string[] values)
        {
            foreach (var value in values) if (!string.IsNullOrWhiteSpace(value)) return value.Trim();
            return DefaultCaseId;
        }

        public IEnumerator GetDiary(string diaryId, bool wait, Action<CaseDiaryData> success, Action<string> failure, Action notFound) =>
            SendJson($"{baseUrl}/diaries/{UnityWebRequest.EscapeURL(diaryId)}{(wait ? "?wait=true" : string.Empty)}", UnityWebRequest.kHttpVerbGET, null, wait ? DiaryTurnTimeoutSeconds : 30, success, failure, notFound);

        public IEnumerator SubmitDiaryTurn(string diaryId, string text, bool advance, string speakerName, Action<DiaryUpdateData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/diaries/{UnityWebRequest.EscapeURL(diaryId)}/turns", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(new DiaryTurnBody { text = text, advance = advance, speaker_name = speakerName }), DiaryTurnTimeoutSeconds, success, failure, null);

        public IEnumerator AdjournDiary(string diaryId, string note, Action<CaseDiaryData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/diaries/{UnityWebRequest.EscapeURL(diaryId)}/adjourn", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(new AdjournBody { note = note }), DiaryTurnTimeoutSeconds, success, failure, null);

        public IEnumerator ResumeDiary(string diaryId, Action<DiaryUpdateData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/diaries/{UnityWebRequest.EscapeURL(diaryId)}/resume", UnityWebRequest.kHttpVerbPOST, "{}", DiaryTurnTimeoutSeconds, success, failure, null);

        public IEnumerator DeliverVerdict(string diaryId, Action<CaseDiaryData> success, Action<string> failure) =>
            SendJson($"{baseUrl}/diaries/{UnityWebRequest.EscapeURL(diaryId)}/verdict", UnityWebRequest.kHttpVerbPOST, "{}", DiaryTurnTimeoutSeconds, success, failure, null);

        private IEnumerator SendJson<T>(string url, string method, string body, int timeout, Action<T> success, Action<string> failure, Action notFound)
        {
            using (var request = CourtDevice.Mine(new UnityWebRequest(url, method)))
            {
                if (body != null) { request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(body)); request.SetRequestHeader("Content-Type", "application/json"); }
                request.downloadHandler = new DownloadHandlerBuffer();
                request.timeout = timeout; CourtLanguage.On(request);
                Debug.Log($"Courtroom API {method} {url}");
                yield return request.SendWebRequest();
                if (request.responseCode == 404 && notFound != null) { notFound(); yield break; }
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                T value;
                try { value = JsonUtility.FromJson<T>(request.downloadHandler.text); }
                catch (Exception exception) { failure($"Invalid case diary response: {exception.Message}"); yield break; }
                success(value);
            }
        }

        private static string ErrorDetail(UnityWebRequest request)
        {
            var body = request.downloadHandler == null ? null : request.downloadHandler.text;
            if (!string.IsNullOrWhiteSpace(body))
            {
                try
                {
                    var error = JsonUtility.FromJson<ApiError>(body);
                    if (error != null && !string.IsNullOrWhiteSpace(error.detail)) return error.detail;
                }
                catch (Exception) { /* A proxy may return HTML or a structured validation array. */ }
            }
            return request.error;
        }
    }
}
