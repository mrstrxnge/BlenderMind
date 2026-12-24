import AppKit
import CoreGraphics
import SceneKit

// MARK: - Datentypen aus world/city.json und live.json

struct Heightmap: Codable {
    let x0: Double
    let y0: Double
    let step: Double
    let w: Int
    let h: Int
    let z: [[Double]]
}

struct CityBlob: Codable {
    let name: String
    let bounds: [Double]
    let spawn: [Double]
    let blockers: [[Double]]
    let ground_z: Double?
    let heightmap: Heightmap?
}

struct MindReading: Codable {
    let mood, arousal, control, confidence, mental, seconds: Double
    let events: Int
    let sleep: Bool
    let focusName: String?
    let changes: [[String]]
}

struct LiveState: Codable {
    let mind: MindReading?
    let scores: [String: Double]?
    let body: [String: Double]?
    let tick: Int
    let x: Double
    let y: Double
    let yaw: Double
    let boredom: Double
    let aktion: String?
    let aktion_bis: Double?
    let pause: Bool?
    let ts: Double?
}

/// 2D-Hindernis in Blender-Koordinaten (x ost, y nord).
struct Obstacle {
    let isBox: Bool
    let x0: Double
    let x1: Double
    let y0: Double
    let y1: Double
    let r: Double

    static func box(_ x0: Double, _ x1: Double, _ y0: Double, _ y1: Double) -> Obstacle {
        Obstacle(isBox: true, x0: x0, x1: x1, y0: y0, y1: y1, r: 0)
    }

    static func circle(_ cx: Double, _ cy: Double, _ r: Double) -> Obstacle {
        Obstacle(isBox: false, x0: cx, x1: cx, y0: cy, y1: cy, r: r)
    }
}

// MARK: - Szene: Creek Village als SceneKit-Game-Fenster + Beobachter-Charakter (WASD)

/// Lädt Creek Village (world/city.usdz), die Figur der KI (world/char_robot.usdz) und
/// spiegelt den Live-Zustand (live.json) in die Szene.
/// Abbildung Blender → SceneKit: (x, y, z) → (x, z, −y); Blick eulerAngles.y = −yaw.
/// Der Beobachter ist ein zweiter Charakter (orange), der mit WASD frei herumläuft;
/// in First Person ist die Kamera der Beobachter (Augenhöhe 1,6 m).
final class SceneController: NSObject, ObservableObject, SCNSceneRendererDelegate {
    let scene = SCNScene()
    private(set) var cameraNode: SCNNode?
    private var charNode = SCNNode()
    private var loaded = false

    // Beobachter-Charakter
    let playerNode = SCNNode()
    private(set) var playerPos = SIMD2<Double>(0.0, 0.0)   // Blender-Koordinaten (x, y)
    private(set) var playerYaw = 0.0
    private var obstacles: [Obstacle] = []
    private var boundsRect = SIMD4<Double>(-10, 10, -10, 10)
    private var heightmap: Heightmap?
    private var groundZ = 0.0
    // First-Person-Kamera: Yaw-Knoten (Kopf) → Pitch-Knoten → Kamera. Kein Roll möglich.
    private var camYawNode: SCNNode?
    private var camPitchNode: SCNNode?
    private var camYaw = 0.0          // 0 = Norden, 90 = Osten
    private var camPitch = -5.0       // + = nach oben, − = nach unten
    private let lookSensitivity = 0.15
    private(set) var lookMode = false // Maus-Blick aktiv (Cursor unsichtbar + entkoppelt)
    private var savedCursor = CGPoint.zero
    // Render-Bedarf: nur zeichnen, wenn sich etwas bewegt (das Wesen läuft oder der Spieler tippt/schaut)
    // → SceneKit verbrennt nicht permanent GPU, llama-server bekommt die volle Metal-Leistung.
    private var beingActiveUntil = 0.0
    private var recentInputUntil = 0.0
    private var pressedKeys = Set<String>()
    private var keyMonitor: Any?
    private var moveTimer: Timer?
    private let playerRadius = 0.22
    private let playerSpeed = 2.8
    // Mess-Haken: dauerhaft rendern (BM_FORCE_PLAY=1) und fps in Datei schreiben (BM_FPS_FILE)
    private let forcePlay = ProcessInfo.processInfo.environment["BM_FORCE_PLAY"] == "1"
    private let fpsFile = ProcessInfo.processInfo.environment["BM_FPS_FILE"] ?? ""
    private var lastFpsWrite = 0.0

    @Published var fps: Double = 0
    weak var view: SCNView?
    private let fpsLock = NSLock()
    private var frameCount = 0
    private var fpsWindowStart = CFAbsoluteTimeGetCurrent()

    deinit {
        if let m = keyMonitor { NSEvent.removeMonitor(m) }
        moveTimer?.invalidate()
    }

    func load(layoutURL: URL, cityUSDZ: URL, robotUSDZ: URL) {
        guard !loaded, let data = try? Data(contentsOf: layoutURL),
              let blob = try? JSONDecoder().decode(CityBlob.self, from: data) else { return }
        loaded = true

        scene.background.contents = NSColor(calibratedRed: 0.55, green: 0.72, blue: 0.95, alpha: 1)

        // Licht: Sonne + Ambient. Schatten (zweiter Renderdurchgang über 7 Mio Tris) standardmäßig aus;
        // mit BM_SHADOW=1 wieder an (A/B-Messung).
        let shadowsOn = ProcessInfo.processInfo.environment["BM_SHADOW"] == "1"
        let sun = SCNNode()
        sun.light = SCNLight()
        sun.light?.type = .directional
        sun.light?.castsShadow = shadowsOn
        if shadowsOn {
            sun.light?.shadowRadius = 2
            sun.light?.shadowColor = NSColor(white: 0, alpha: 0.35)
        }
        sun.light?.intensity = 1100
        sun.eulerAngles = SCNVector3(-CGFloat.pi / 3, -CGFloat.pi / 5, 0)
        scene.rootNode.addChildNode(sun)

        let ambient = SCNNode()
        ambient.light = SCNLight()
        ambient.light?.type = .ambient
        ambient.light?.intensity = 420
        ambient.light?.color = NSColor(calibratedWhite: 0.92, alpha: 1)
        scene.rootNode.addChildNode(ambient)

        // Fertig gestaltete Stadt (USDZ, aus Blender exportiert)
        if let city = try? SCNScene(url: cityUSDZ, options: nil) {
            for c in city.rootNode.childNodes {
                c.removeFromParentNode()
                scene.rootNode.addChildNode(c)
            }
        }

        // Roboter-Figur (KI) — Knoten bewegt sich wie in Blender über char_root
        charNode.name = "char_root"
        if let robot = try? SCNScene(url: robotUSDZ, options: nil) {
            for c in robot.rootNode.childNodes {
                c.removeFromParentNode()
                charNode.addChildNode(c)
            }
        }
        scene.rootNode.addChildNode(charNode)

        // Spawn des Beobachters aus city.json
        if blob.spawn.count >= 2 {
            playerPos = SIMD2(blob.spawn[0], blob.spawn[1])
            if blob.spawn.count >= 3 {
                playerYaw = blob.spawn[2]
                camYaw = blob.spawn[2]
            }
        }
        if blob.bounds.count >= 4 {
            boundsRect = SIMD4(blob.bounds[0], blob.bounds[1], blob.bounds[2], blob.bounds[3])
        }
        groundZ = blob.ground_z ?? 0.0
        heightmap = blob.heightmap

        buildObstacles(blob)
        buildPlayerNode()

        // First-Person-Kamera-Rig: yawNode (Augenhöhe) → pitchNode → Kamera
        let yawNode = SCNNode()
        scene.rootNode.addChildNode(yawNode)
        camYawNode = yawNode
        let pitchNode = SCNNode()
        yawNode.addChildNode(pitchNode)
        camPitchNode = pitchNode
        let cam = SCNNode()
        cam.camera = SCNCamera()
        cam.camera?.fieldOfView = 75
        cam.camera?.zNear = 0.05
        cam.camera?.zFar = 250
        pitchNode.addChildNode(cam)
        cameraNode = cam
        updateCamera()
        startMovement()
    }

    /// Hot-Reload: Szene komplett neu aufbauen (nach Karten-Änderung), Timer/Key-Monitor bleiben.
    func reload(layoutURL: URL, cityUSDZ: URL, robotUSDZ: URL) {
        exitLookMode()
        for c in scene.rootNode.childNodes { c.removeFromParentNode() }
        loaded = false
        cameraNode = nil
        charNode = SCNNode()
        playerNode.childNodes.forEach { $0.removeFromParentNode() }
        camYawNode = nil
        camPitchNode = nil
        obstacles = []
        heightmap = nil
        lookMode = false
        load(layoutURL: layoutURL, cityUSDZ: cityUSDZ, robotUSDZ: robotUSDZ)
    }

    // MARK: - Beobachter-Charakter (WASD)

    private func buildObstacles(_ blob: CityBlob) {
        obstacles = []
        for b in blob.blockers where b.count >= 4 {
            obstacles.append(.box(b[0], b[2], b[1], b[3]))
        }
    }

    private func buildPlayerNode() {
        let orange = NSColor(calibratedRed: 1.0, green: 0.52, blue: 0.08, alpha: 1)
        let bodyMat = SCNMaterial()
        bodyMat.diffuse.contents = orange
        bodyMat.roughness.contents = 0.55

        let capsule = SCNCapsule(capRadius: 0.26, height: 1.7)
        capsule.materials = [bodyMat]
        let body = SCNNode(geometry: capsule)
        body.position = SCNVector3(0, 0.85, 0)
        playerNode.addChildNode(body)

        let headGeo = SCNSphere(radius: 0.2)
        headGeo.materials = [bodyMat]
        let head = SCNNode(geometry: headGeo)
        head.position = SCNVector3(0, 1.5, 0)
        playerNode.addChildNode(head)

        let eyeMat = SCNMaterial()
        eyeMat.diffuse.contents = NSColor(calibratedWhite: 0.05, alpha: 1)
        for sx in [-0.07, 0.07] {
            let e = SCNNode(geometry: SCNSphere(radius: 0.035))
            e.geometry?.materials = [eyeMat]
            e.position = SCNVector3(sx, 1.53, -0.19)
            playerNode.addChildNode(e)
        }
        playerNode.name = "observer_root"
        playerNode.position = SCNVector3(CGFloat(playerPos.x), CGFloat(groundHeight(playerPos.x, playerPos.y)), CGFloat(-playerPos.y))
        playerNode.isHidden = true      // First Person: die Kamera IST der Beobachter (Augenhöhe)
        scene.rootNode.addChildNode(playerNode)
    }

    /// Bodenhöhe für die Live-Ansicht (öffentlich).
    func terrainHeight(_ x: Double, _ y: Double) -> Double { groundHeight(x, y) }

    /// Bodenhöhe (Blender-z) bilinear aus der Höhenkarte; sonst ground_z.
    private func groundHeight(_ x: Double, _ y: Double) -> Double {
        guard let hm = heightmap, hm.w > 1, hm.h > 1 else { return groundZ }
        let fx = (x - hm.x0) / hm.step - 0.5
        let fy = (y - hm.y0) / hm.step - 0.5
        let i0 = min(max(Int(fx.rounded(.down)), 0), hm.w - 1)
        let j0 = min(max(Int(fy.rounded(.down)), 0), hm.h - 1)
        let i1 = min(hm.w - 1, i0 + 1)
        let j1 = min(hm.h - 1, j0 + 1)
        let tx = min(1.0, max(0.0, fx - Double(i0)))
        let ty = min(1.0, max(0.0, fy - Double(j0)))
        func v(_ j: Int, _ i: Int) -> Double {
            let val = hm.z[j][i]
            return val > -50 ? val : groundZ
        }
        let a = v(j0, i0) * (1 - tx) + v(j0, i1) * tx
        let b = v(j1, i0) * (1 - tx) + v(j1, i1) * tx
        return a * (1 - ty) + b * ty
    }

    private func blocked(_ x: Double, _ y: Double) -> Bool {
        let m = 0.35
        if x < boundsRect.x + m || x > boundsRect.y - m || y < boundsRect.z + m || y > boundsRect.w - m { return true }
        for o in obstacles {
            if o.isBox {
                let nx = min(max(x, o.x0), o.x1)
                let ny = min(max(y, o.y0), o.y1)
                if hypot(x - nx, y - ny) < playerRadius - 1e-9 { return true }
            } else if hypot(x - o.x0, y - o.y0) < playerRadius + o.r - 1e-9 {
                return true
            }
        }
        return false
    }

    /// First-Person: Yaw am Kopf-Knoten, Pitch am Kamera-Knoten → Horizont bleibt immer gerade.
    private func updateCamera() {
        camYawNode?.position = SCNVector3(CGFloat(playerPos.x), CGFloat(groundHeight(playerPos.x, playerPos.y) + 1.6), CGFloat(-playerPos.y))
        camYawNode?.eulerAngles = SCNVector3(0, CGFloat(-camYaw * .pi / 180.0), 0)
        camPitchNode?.eulerAngles = SCNVector3(CGFloat(camPitch * .pi / 180.0), 0, 0)
    }

    /// Maus-Bewegung (ohne Klicken, Cursor ist entkoppelt): rechts = Blick nach rechts, oben = hoch.
    func look(dx: Double, dy: Double) {
        recentInputUntil = Date().timeIntervalSince1970 + 0.3
        camYaw += dx * lookSensitivity
        if camYaw > 180 { camYaw -= 360 }
        if camYaw < -180 { camYaw += 360 }
        camPitch = min(75, max(-75, camPitch - dy * lookSensitivity))
        updateCamera()
    }

    var isTyping: Bool { NSApp.keyWindow?.firstResponder is NSTextView }

    /// Maus-Blick an (Apple-Referenz „Cursor Confinement (Mouse-Look)"):
    /// Cursor vom Zeiger entkoppeln, verstecken, in die Fenstermitte setzen.
    func enterLookMode() {
        guard !lookMode, !isTyping, let view, let window = view.window, window.isKeyWindow else { return }
        lookMode = true
        let nsPos = NSEvent.mouseLocation
        let h = NSScreen.main?.frame.height ?? 0
        savedCursor = CGPoint(x: nsPos.x, y: h - nsPos.y)        // NSEvent: unten-links, CGWarp: oben-links
        CGAssociateMouseAndMouseCursorPosition(0)
        CGDisplayHideCursor(CGMainDisplayID())
        let f = window.frame
        CGWarpMouseCursorPosition(CGPoint(x: f.midX, y: h - f.midY))
        pressedKeys.removeAll()
    }

    /// Maus-Blick aus: Cursor wieder verbinden, an alte Stelle zurück, sichtbar machen.
    func exitLookMode() {
        guard lookMode else { return }
        lookMode = false
        CGAssociateMouseAndMouseCursorPosition(1)
        CGWarpMouseCursorPosition(savedCursor)
        CGDisplayShowCursor(CGMainDisplayID())
        pressedKeys.removeAll()
    }

    @objc private func appDidBecomeActive() {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in
            guard let self, let w = self.view?.window, w.isKeyWindow, !self.isTyping else { return }
            self.enterLookMode()
        }
    }

    @objc private func appWillResignActive() { exitLookMode() }

    private func startMovement() {
        if moveTimer == nil {
            let t = Timer(timeInterval: 1.0 / 60.0, repeats: true) { [weak self] _ in self?.stepMovement() }
            RunLoop.main.add(t, forMode: .common)
            moveTimer = t
        }
        if keyMonitor == nil {
            keyMonitor = NSEvent.addLocalMonitorForEvents(matching: [.keyDown, .keyUp, .mouseMoved]) { [weak self] ev in
                guard let self else { return ev }
                // Esc: Maus wieder frei (für Buttons/Chat); Klick ins 3D-Bild holt den Maus-Blick zurück.
                if ev.type == .keyDown && ev.keyCode == 53 {
                    self.exitLookMode()
                    return nil
                }
                // Chat-Eingabe (Textfeld) hat Vorrang: dort tippen darf W/A/S/D schreiben.
                if self.isTyping {
                    self.exitLookMode()
                    self.pressedKeys.removeAll()
                    return ev
                }
                if ev.type == .mouseMoved {
                    if self.lookMode {
                        self.look(dx: Double(ev.deltaX), dy: Double(ev.deltaY))
                        return nil
                    }
                    return ev
                }
                if ev.modifierFlags.contains(.command) || ev.modifierFlags.contains(.option) || ev.modifierFlags.contains(.control) {
                    return ev
                }
                guard let ch = ev.charactersIgnoringModifiers?.lowercased(), ["w", "a", "s", "d"].contains(ch) else {
                    return ev
                }
                if ev.type == .keyDown {
                    self.pressedKeys.insert(ch)
                } else {
                    self.pressedKeys.remove(ch)
                }
                return nil
            }
        }
        NotificationCenter.default.addObserver(self, selector: #selector(appDidBecomeActive),
                                               name: NSApplication.didBecomeActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(appWillResignActive),
                                               name: NSApplication.willResignActiveNotification, object: nil)
    }

    private func stepMovement() {
        let dt = 1.0 / 60.0
        var f = 0.0, s = 0.0
        if pressedKeys.contains("w") { f += 1 }
        if pressedKeys.contains("s") { f -= 1 }
        if pressedKeys.contains("d") { s += 1 }
        if pressedKeys.contains("a") { s -= 1 }
        if f != 0 || s != 0 {
            recentInputUntil = Date().timeIntervalSince1970 + 0.3
            // Blickrichtung des Beobachters auf dem Boden (Blender-Koordinaten x ost, y nord)
            let rad = camYaw * .pi / 180.0
            let fx = sin(rad), fy = cos(rad)     // vorwärts (wobei die Kamera schaut)
            let rx = fy, ry = -fx                // rechts
            var mx = f * fx + s * rx
            var my = f * fy + s * ry
            let len = (mx * mx + my * my).squareRoot()
            if len > 0 {
                mx /= len
                my /= len
            }
            let step = playerSpeed * dt
            let nx = playerPos.x + mx * step
            let ny = playerPos.y + my * step
            if !blocked(nx, ny) {
                playerPos = SIMD2(nx, ny)
            } else if !blocked(nx, playerPos.y) {
                playerPos.x = nx
            } else if !blocked(playerPos.x, ny) {
                playerPos.y = ny
            }
            playerYaw = camYaw                 // Beobachter blickt, wohin die Kamera schaut
        }
        playerNode.position = SCNVector3(CGFloat(playerPos.x), CGFloat(groundHeight(playerPos.x, playerPos.y)), CGFloat(-playerPos.y))
        playerNode.eulerAngles.y = CGFloat(-playerYaw * .pi / 180.0)
        updateCamera()
        // isPlaying nur an, solange Bewegung läuft (Wesen unterwegs oder Eingabe frisch); BM_FORCE_PLAY für Messungen
        if let v = view {
            let needed = forcePlay || Date().timeIntervalSince1970 < max(beingActiveUntil, recentInputUntil)
            if v.isPlaying != needed { v.isPlaying = needed }
        }
    }

    // MARK: - Live-Zustand übernehmen

    /// Live-Zustand in die Szene übernehmen (0,1 s Überblendung → flüssige Bewegung).
    func apply(_ live: LiveState) {
        if let end = live.aktion_bis, end > 0, (live.pause ?? false) == false {
            beingActiveUntil = max(beingActiveUntil, end + 0.4)   // Aktion läuft noch: Szene soll rendern
        }
        SCNTransaction.begin()
        SCNTransaction.animationDuration = 0.12
        charNode.position = SCNVector3(CGFloat(live.x), CGFloat(groundHeight(live.x, live.y)), CGFloat(-live.y))
        let heading = CGFloat(-live.yaw * .pi / 180.0)
        let delta = heading - charNode.eulerAngles.y
        charNode.eulerAngles.y += atan2(sin(delta), cos(delta))
        charNode.eulerAngles.z = CGFloat(live.body?["sway"] ?? 0)
        charNode.eulerAngles.x = CGFloat(live.body?["lean"] ?? 0)
        SCNTransaction.commit()
    }

    // MARK: fps-Zähler (SceneKit ruft das im Render-Thread auf)

    func renderer(_ renderer: SCNSceneRenderer, updateAtTime time: TimeInterval) {
        fpsLock.lock()
        frameCount += 1
        let now = CFAbsoluteTimeGetCurrent()
        var measured = 0.0
        if now - fpsWindowStart >= 0.5 {
            measured = Double(frameCount) / (now - fpsWindowStart)
            frameCount = 0
            fpsWindowStart = now
        }
        fpsLock.unlock()
        if measured > 0 {
            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.fps = measured
                if !self.fpsFile.isEmpty, now - self.lastFpsWrite >= 1.0 {
                    self.lastFpsWrite = now
                    try? String(format: "%.1f", measured).write(toFile: self.fpsFile, atomically: true, encoding: .utf8)
                }
            }
        }
    }
}
