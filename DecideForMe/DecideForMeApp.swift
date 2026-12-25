//
//  DecideForMeApp.swift
//  DecideForMe
//

import SwiftUI
import UIKit

@main
struct DecideForMeApp: App {
    init() {
        if let url = URL(string: "https://smolkapps.com/api/versions/decide-for-me.json") {
            VersionEnforcer.shared.configure(policyURL: url)
        }
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .enforceAppVersion()
        }
    }
}

// MARK: - Startup Version Enforcement

public struct LocalizedVersionCopy: Codable, Equatable {
    public let maintenanceTitle: String?
    public let maintenanceMessage: String?
    public let hardUpdateTitle: String?
    public let hardUpdateMessage: String?
    public let softUpdateTitle: String?
    public let softUpdateMessage: String?

    public init(
        maintenanceTitle: String? = nil,
        maintenanceMessage: String? = nil,
        hardUpdateTitle: String? = nil,
        hardUpdateMessage: String? = nil,
        softUpdateTitle: String? = nil,
        softUpdateMessage: String? = nil
    ) {
        self.maintenanceTitle = maintenanceTitle
        self.maintenanceMessage = maintenanceMessage
        self.hardUpdateTitle = hardUpdateTitle
        self.hardUpdateMessage = hardUpdateMessage
        self.softUpdateTitle = softUpdateTitle
        self.softUpdateMessage = softUpdateMessage
    }

    enum CodingKeys: String, CodingKey {
        case maintenanceTitle = "maintenance_title"
        case maintenanceMessage = "maintenance_message"
        case hardUpdateTitle = "hard_update_title"
        case hardUpdateMessage = "hard_update_message"
        case softUpdateTitle = "soft_update_title"
        case softUpdateMessage = "soft_update_message"
    }
}

public struct VersionPolicy: Codable, Equatable {
    public let minSupportedVersion: String
    public let latestVersion: String
    public let blockedVersions: [String]?
    public let maintenanceMode: Bool?
    public let maintenanceTitle: String?
    public let maintenanceMessage: String?
    public let storeUrlIos: String?
    public let storeUrlFallback: String?
    public let hardUpdateTitle: String?
    public let hardUpdateMessage: String?
    public let softUpdateTitle: String?
    public let softUpdateMessage: String?
    public let i18n: [String: LocalizedVersionCopy]?

    public init(
        minSupportedVersion: String,
        latestVersion: String,
        blockedVersions: [String]? = nil,
        maintenanceMode: Bool? = nil,
        maintenanceTitle: String? = nil,
        maintenanceMessage: String? = nil,
        storeUrlIos: String? = nil,
        storeUrlFallback: String? = nil,
        hardUpdateTitle: String? = nil,
        hardUpdateMessage: String? = nil,
        softUpdateTitle: String? = nil,
        softUpdateMessage: String? = nil,
        i18n: [String: LocalizedVersionCopy]? = nil
    ) {
        self.minSupportedVersion = minSupportedVersion
        self.latestVersion = latestVersion
        self.blockedVersions = blockedVersions
        self.maintenanceMode = maintenanceMode
        self.maintenanceTitle = maintenanceTitle
        self.maintenanceMessage = maintenanceMessage
        self.storeUrlIos = storeUrlIos
        self.storeUrlFallback = storeUrlFallback
        self.hardUpdateTitle = hardUpdateTitle
        self.hardUpdateMessage = hardUpdateMessage
        self.softUpdateTitle = softUpdateTitle
        self.softUpdateMessage = softUpdateMessage
        self.i18n = i18n
    }

    enum CodingKeys: String, CodingKey {
        case minSupportedVersion = "min_supported_version"
        case latestVersion = "latest_version"
        case blockedVersions = "blocked_versions"
        case maintenanceMode = "maintenance_mode"
        case maintenanceTitle = "maintenance_title"
        case maintenanceMessage = "maintenance_message"
        case storeUrlIos = "store_url_ios"
        case storeUrlFallback = "store_url_fallback"
        case hardUpdateTitle = "hard_update_title"
        case hardUpdateMessage = "hard_update_message"
        case softUpdateTitle = "soft_update_title"
        case softUpdateMessage = "soft_update_message"
        case i18n
    }

    public func localizedCopy(for localeIdentifier: String) -> LocalizedVersionCopy? {
        guard let i18n, !i18n.isEmpty else { return nil }
        let normalized = localeIdentifier.replacingOccurrences(of: "_", with: "-")
        if let exact = i18n[normalized] ?? i18n[localeIdentifier] {
            return exact
        }
        let parts = normalized.split(separator: "-")
        if parts.count >= 2 {
            let twoPart = "\(parts[0])-\(parts[1])"
            if let match = i18n[twoPart] {
                return match
            }
        }
        if let base = parts.first.map(String.init) {
            if let match = i18n[base] {
                return match
            }
            if base == "nb", let noMatch = i18n["no"] {
                return noMatch
            }
            if base == "no", let nbMatch = i18n["nb"] {
                return nbMatch
            }
        }
        return nil
    }
}

public enum EnforcementAction: Equatable {
    case none
    case maintenance(title: String, message: String)
    case hardUpdate(title: String, message: String, url: URL)
    case softUpdate(title: String, message: String, url: URL, version: String)
}

@MainActor
public final class VersionEnforcer: ObservableObject {
    public static let shared = VersionEnforcer()

    @Published public private(set) var activeAction: EnforcementAction = .none

    private var policyURL: URL?
    private var lastCheckTime: Date?
    private let throttleInterval: TimeInterval = 900
    private var dismissedSoftVersion: String?
    private let fallbackStoreURL = URL(string: "https://apps.apple.com/app/id6785593979")!
    private var foregroundObserver: NSObjectProtocol?
    private static let posixLocale = Locale(identifier: "en_US_POSIX")
    private static let boilerplateEnglishCopy: Set<String> = [
        "Scheduled Maintenance",
        "Decide For Me is undergoing scheduled maintenance.",
        "Decide For Me services are undergoing scheduled maintenance.",
        "Update Required",
        "This version of Decide For Me is no longer supported. Please update to continue.",
        "A newer version of Decide For Me is required to continue.",
        "New Version Available",
        "Update Available",
        "A newer version of Decide For Me is available."
    ]

    public init() {
        foregroundObserver = NotificationCenter.default.addObserver(
            forName: UIApplication.willEnterForegroundNotification,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor [weak self] in
                await self?.checkForUpdates(force: false)
            }
        }
    }

    deinit {
        if let foregroundObserver {
            NotificationCenter.default.removeObserver(foregroundObserver)
        }
    }

    public func configure(policyURL: URL) {
        self.policyURL = policyURL
        Task { [weak self] in
            await self?.checkForUpdates(force: true)
        }
    }

    public func checkForUpdates(force: Bool = false) async {
        guard NSClassFromString("XCTestCase") == nil,
              !CommandLine.arguments.contains(where: {
                  $0.lowercased(with: Self.posixLocale) == "-uitesting"
              }),
              let url = policyURL else { return }
        if !force, let last = lastCheckTime, Date().timeIntervalSince(last) < throttleInterval {
            return
        }
        lastCheckTime = Date()

        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 3.0)
        request.httpMethod = "GET"
        request.setValue("no-cache", forHTTPHeaderField: "Cache-Control")

        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            guard let http = response as? HTTPURLResponse, http.statusCode == 200 else { return }
            let policy = try JSONDecoder().decode(VersionPolicy.self, from: data)
            let current = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0.0"
            activeAction = evaluate(policy: policy, currentVersion: current)
        } catch {
            // Fail-open when offline or timed out.
        }
    }

    public func evaluate(
        policy: VersionPolicy,
        currentVersion: String,
        preferredLocale: String = Bundle.main.preferredLocalizations.first ?? Locale.current.identifier
    ) -> EnforcementAction {
        let localeOverride = policy.localizedCopy(for: preferredLocale)
        let isEnglish = preferredLocale
            .lowercased(with: Self.posixLocale)
            .hasPrefix("en")

        func resolve(i18nValue: String?, rootValue: String?, fallback: String) -> String {
            if let i18nValue, !i18nValue.isEmpty {
                return i18nValue
            }
            if let rootValue, !rootValue.isEmpty {
                if isEnglish || !Self.boilerplateEnglishCopy.contains(rootValue) {
                    return rootValue
                }
            }
            return fallback
        }

        if policy.maintenanceMode == true {
            return .maintenance(
                title: resolve(
                    i18nValue: localeOverride?.maintenanceTitle,
                    rootValue: policy.maintenanceTitle,
                    fallback: String(localized: "Scheduled Maintenance", comment: "Title shown when the app is temporarily in maintenance mode")
                ),
                message: resolve(
                    i18nValue: localeOverride?.maintenanceMessage,
                    rootValue: policy.maintenanceMessage,
                    fallback: String(localized: "Decide For Me is undergoing scheduled maintenance.", comment: "Message shown when the app is undergoing scheduled maintenance")
                )
            )
        }

        let targetURL = URL(string: policy.storeUrlIos ?? "")
            ?? URL(string: policy.storeUrlFallback ?? "")
            ?? fallbackStoreURL

        if let blocked = policy.blockedVersions, blocked.contains(currentVersion) {
            return .hardUpdate(
                title: resolve(
                    i18nValue: localeOverride?.hardUpdateTitle,
                    rootValue: policy.hardUpdateTitle,
                    fallback: String(localized: "Update Required", comment: "Title for mandatory app update screen")
                ),
                message: resolve(
                    i18nValue: localeOverride?.hardUpdateMessage,
                    rootValue: policy.hardUpdateMessage,
                    fallback: String(localized: "This version of Decide For Me is no longer supported. Please update to continue.", comment: "Message shown when a specific installed app version has been blocked")
                ),
                url: targetURL
            )
        }

        if compareSemVer(currentVersion, policy.minSupportedVersion) == .orderedAscending {
            return .hardUpdate(
                title: resolve(
                    i18nValue: localeOverride?.hardUpdateTitle,
                    rootValue: policy.hardUpdateTitle,
                    fallback: String(localized: "Update Required", comment: "Title for mandatory app update screen")
                ),
                message: resolve(
                    i18nValue: localeOverride?.hardUpdateMessage,
                    rootValue: policy.hardUpdateMessage,
                    fallback: String(localized: "A newer version of Decide For Me is required to continue.", comment: "Message shown when installed version is older than minimum supported version")
                ),
                url: targetURL
            )
        }

        if compareSemVer(currentVersion, policy.latestVersion) == .orderedAscending,
           dismissedSoftVersion != policy.latestVersion {
            let localizedSoftMessage = String(
                format: String(
                    localized: "A newer version of Decide For Me (%@) is available.",
                    comment: "Soft update prompt message with latest version number placeholder"
                ),
                locale: .current,
                policy.latestVersion
            )
            return .softUpdate(
                title: resolve(
                    i18nValue: localeOverride?.softUpdateTitle,
                    rootValue: policy.softUpdateTitle,
                    fallback: String(localized: "New Version Available", comment: "Title for optional app update alert")
                ),
                message: resolve(
                    i18nValue: localeOverride?.softUpdateMessage,
                    rootValue: policy.softUpdateMessage,
                    fallback: localizedSoftMessage
                ),
                url: targetURL,
                version: policy.latestVersion
            )
        }

        return .none
    }

    public func dismissSoftUpdate() {
        if case .softUpdate(_, _, _, let version) = activeAction {
            dismissedSoftVersion = version
        }
        activeAction = .none
    }

    public func compareSemVer(_ v1: String, _ v2: String) -> ComparisonResult {
        let trim = CharacterSet(charactersIn: "vV ")
        let p1 = v1.trimmingCharacters(in: trim).split(separator: ".").compactMap { Int($0) }
        let p2 = v2.trimmingCharacters(in: trim).split(separator: ".").compactMap { Int($0) }
        let maxCount = max(p1.count, p2.count)
        for i in 0..<maxCount {
            let a = i < p1.count ? p1[i] : 0
            let b = i < p2.count ? p2[i] : 0
            if a < b { return .orderedAscending }
            if a > b { return .orderedDescending }
        }
        return .orderedSame
    }
}

public struct VersionEnforcementModifier: ViewModifier {
    @ObservedObject var enforcer = VersionEnforcer.shared

    public func body(content: Content) -> some View {
        ZStack {
            content
                .allowsHitTesting(!isBlocking)

            switch enforcer.activeAction {
            case .hardUpdate(let title, let message, let url):
                ZStack {
                    Color(.systemBackground).ignoresSafeArea()
                    VStack(spacing: 20) {
                        Image(systemName: "arrow.triangle.2.circlepath.circle.fill")
                            .font(.system(size: 64))
                            .foregroundStyle(.blue)
                        Text(title)
                            .font(.title2.bold())
                        Text(message)
                            .font(.body)
                            .multilineTextAlignment(.center)
                            .foregroundStyle(.secondary)
                            .padding(.horizontal, 28)
                        Button {
                            UIApplication.shared.open(url)
                        } label: {
                            Text("Update Now", comment: "Button title to open the App Store and update immediately")
                                .font(.headline)
                                .multilineTextAlignment(.center)
                                .lineLimit(2)
                                .minimumScaleFactor(0.85)
                                .frame(maxWidth: .infinity)
                                .padding()
                                .background(.blue, in: RoundedRectangle(cornerRadius: 14))
                                .foregroundStyle(.white)
                        }
                        .padding(.horizontal, 36)
                    }
                }
                .zIndex(100)
            case .maintenance(let title, let message):
                ZStack {
                    Color(.systemBackground).ignoresSafeArea()
                    VStack(spacing: 20) {
                        Image(systemName: "wrench.and.screwdriver.fill")
                            .font(.system(size: 60))
                            .foregroundStyle(.orange)
                        Text(title)
                            .font(.title2.bold())
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, 24)
                        Text(message)
                            .font(.body)
                            .multilineTextAlignment(.center)
                            .foregroundStyle(.secondary)
                            .padding(.horizontal, 28)
                    }
                }
                .zIndex(100)
            case .softUpdate, .none:
                EmptyView()
            }
        }
        .alert(
            softTitle,
            isPresented: Binding(
                get: { if case .softUpdate = enforcer.activeAction { return true }; return false },
                set: { if !$0 { enforcer.dismissSoftUpdate() } }
            ),
            actions: {
                if case .softUpdate(_, _, let url, _) = enforcer.activeAction {
                    Button(String(localized: "Update", comment: "Button in optional update alert to open App Store")) {
                        UIApplication.shared.open(url)
                        enforcer.dismissSoftUpdate()
                    }
                    Button(String(localized: "Not Now", comment: "Cancel button in optional update alert"), role: .cancel) {
                        enforcer.dismissSoftUpdate()
                    }
                }
            },
            message: {
                Text(softMessage)
            }
        )
    }

    private var isBlocking: Bool {
        switch enforcer.activeAction {
        case .hardUpdate, .maintenance: return true
        case .softUpdate, .none: return false
        }
    }

    private var softTitle: String {
        if case .softUpdate(let t, _, _, _) = enforcer.activeAction { return t }
        return ""
    }

    private var softMessage: String {
        if case .softUpdate(_, let m, _, _) = enforcer.activeAction { return m }
        return ""
    }
}

public extension View {
    func enforceAppVersion() -> some View {
        modifier(VersionEnforcementModifier())
    }
}
