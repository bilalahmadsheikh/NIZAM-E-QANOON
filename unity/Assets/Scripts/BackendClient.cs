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
        IEnumerator CreateTrial(string difficulty, Action<TrialState> success, Action<string> failure);
        IEnumerator LoadTrial(string sessionId, Action<TrialState> success, Action<string> failure);
        IEnumerator SubmitTrialAction(string sessionId, TrialAction action, Action<TrialState> success, Action<string> failure);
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
            baseUrl = (Environment.GetEnvironmentVariable("NQ_UNITY_BACKEND_URL") ?? config.baseUrl).TrimEnd('/');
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
            using (var request = UnityWebRequest.Get($"{baseUrl}/cases/{CaseId}"))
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
            using (var request = UnityWebRequest.Get($"{baseUrl}/cases/{CaseId}/authorities/{UnityWebRequest.EscapeURL(authorityId)}"))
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
            var request = new UnityWebRequest($"{baseUrl}/session/respond", UnityWebRequest.kHttpVerbPOST);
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

        public IEnumerator CreateTrial(string difficulty, Action<TrialState> success, Action<string> failure)
        {
            var body = string.IsNullOrWhiteSpace(difficulty) ? "{}" : $"{{\"difficulty\":\"{difficulty}\"}}";
            yield return SendTrial($"{baseUrl}/sessions", UnityWebRequest.kHttpVerbPOST, body, success, failure);
        }

        public IEnumerator GetScorecard(RespondRequest body, Action<Scorecard> success, Action<string> failure)
        {
            using var request = new UnityWebRequest($"{baseUrl}/session/scorecard", UnityWebRequest.kHttpVerbPOST);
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
            using var request = UnityWebRequest.Get($"{baseUrl}/sessions/history");
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            try { success(JsonUtility.FromJson<PracticeHistory>(request.downloadHandler.text)); }
            catch (Exception exception) { failure(exception.Message); }
        }

        /// <summary>The trial's prologue and opening of court (D-412), before any session exists.</summary>
        public IEnumerator GetTrialStory(Action<TrialStory> success, Action<string> failure)
        {
            using var request = UnityWebRequest.Get($"{baseUrl}/sessions/story");
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
            try { success(JsonUtility.FromJson<TrialStory>(request.downloadHandler.text)); }
            catch (Exception exception) { failure($"Invalid story: {exception.Message}"); }
        }

        public IEnumerator LoadTrial(string sessionId, Action<TrialState> success, Action<string> failure)
        {
            using (var request = UnityWebRequest.Get($"{baseUrl}/sessions/{sessionId}"))
            {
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
            using (var request = new UnityWebRequest(url, method))
            {
                request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(body)); request.downloadHandler = new DownloadHandlerBuffer(); request.SetRequestHeader("Content-Type", "application/json");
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
        public string BuilderUrl => $"{baseUrl}/builder";

        public IEnumerator ListCases(Action<CaseListingData[]> success, Action<string> failure)
        {
            using (var request = UnityWebRequest.Get($"{baseUrl}/cases"))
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
            using (var request = new UnityWebRequest(url, method))
            {
                if (body != null) { request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(body)); request.SetRequestHeader("Content-Type", "application/json"); }
                request.downloadHandler = new DownloadHandlerBuffer();
                request.timeout = timeout;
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
