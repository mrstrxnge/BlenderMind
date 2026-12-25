import Foundation

struct FoundationState: Decodable {
    let version: Int
    let session: String
    let revision: Int
    let lastSequence: Int
    let phase: String
    let auto: Bool
    let tick: Int
    let world: String
    let pose: [Double]
    let frame: String?
    let frameTick: Int?
    let model: String
    let lastResult: ActionResult?
    let lastReply: String
    let error: String
    let activeRequest: Int?
    let heartbeat: Double
    let importStatus: String?
    let resident: ResidentState?
    let viewFrame: String?
    let viewMode: String?
    let mapRevision: Int?

    struct ActionResult: Decodable {
        let path: [[Double]]?
        let movedM: Double?
        let collided: Bool?
        let message: String?
    }
}

struct FoundationCommand: Encodable {
    let version = 1
    let session: String
    let sequence: Int
    let kind: String
    let text: String
}

struct FoundationAck: Decodable {
    let version: Int
    let session: String
    let sequence: Int
    let accepted: Bool
    let reason: String
}

enum FoundationIPC {
    static func decode<T: Decodable>(_ type: T.Type, from url: URL) throws -> T {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(type, from: Data(contentsOf: url))
    }

    static func command(_ value: FoundationCommand, directory: URL) throws {
        let folder = directory.appendingPathComponent("commands", isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let filename = String(format: "%012lld.json", Int64(value.sequence))
        let path = folder.appendingPathComponent(filename)
        guard !FileManager.default.fileExists(atPath: path.path) else {
            throw CocoaError(.fileWriteFileExists)
        }
        try JSONEncoder().encode(value).write(to: path, options: .atomic)
    }

    static func heartbeat(session: String, directory: URL) throws {
        let data = try JSONSerialization.data(withJSONObject: [
            "version": 1, "session": session, "heartbeat": Date().timeIntervalSince1970
        ])
        try data.write(to: directory.appendingPathComponent("host.json"), options: .atomic)
    }

    static func ack(_ seq: Int, directory: URL) throws -> FoundationAck {
        try decode(FoundationAck.self, from: directory.appendingPathComponent("acks")
            .appendingPathComponent(String(format: "%012lld.json", Int64(seq))))
    }

    static func frameURL(_ state: FoundationState, directory: URL) -> URL? {
        guard let frame = state.frame, let tick = state.frameTick, tick >= 0,
              frame.range(of: "^frames/(r[0-9]+_)?frame_[0-9]+[.]png$", options: .regularExpression) != nil,
              frame.hasSuffix(String(format: "frame_%06lld.png", Int64(tick))) else { return nil }
        return directory.appendingPathComponent(frame)
    }
}

struct ResidentState: Decodable {
    struct Memory: Decodable { let at: Double; let text: String }
    struct Message: Decodable { let who, text: String }
    struct Sample: Decodable { let at, energy, joy, stress: Double }
    struct Interest: Decodable { let count: Int; let value: Double }
    let values, traits: [String: Double]
    let goal, held: String
    let visible: [String]
    let history: [Memory]
    let timeline: [Sample]
    let interests: [String: Interest]
    let seconds, renderMs, modelMs: Double
    let chat: [Message]
    let calls, collisions, successes, failures, tokens: Int
    let target: [Double]
}
