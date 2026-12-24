import AppKit
import SceneKit

// MARK: - Datentypen aus world/layout.json und live.json

struct LayoutBlob: Codable {
    struct Prim: Codable {
        let kind: String
        let name: String
        let center: [Double]
        var size: [Double]?
        var radius: Double?
        var height: Double?
        let color: [Double]
        var rot_z_deg: Double?
        var group: String?
    }

    struct Dynamic: Codable {
        struct Door: Codable {
            let hinge: [Double]
            let center: [Double]
            let size: [Double]
            let knob: [Double]
            let color: [Double]
        }

        struct Char: Codable {
            let radius: Double
            let eye_height: Double
            let height: Double
        }

        let balls: [String]
        let spawn: [Double]
        let char: Char
        let door: Door
    }

    let primitives: [Prim]
    let dynamic: Dynamic
}

struct LiveState: Codable {
    struct Ball: Codable {
        let x: Double
        let y: Double
        let z: Double
        let support: String
    }

    let tick: Int
    let x: Double
    let y: Double
    let yaw: Double
    let balls: [String: Ball]
    let held: String?
    let door_open: Bool
    let boredom: Double
    let aktion: String?
    let aktion_bis: Double?
    let pause: Bool?
    let ts: Double?
}

// MARK: - Szene: der Hof als SceneKit-Game-Fenster

/// Baut die Welt aus world/layout.json und spiegelt den Live-Zustand (live.json) in die Szene.
/// Abbildung Blender → SceneKit: (x, y, z) → (x, z, −y); Blick eulerAngles.y = −yaw.
final class SceneController: NSObject, ObservableObject, SCNSceneRendererDelegate {
    let scene = SCNScene()
    private(set) var cameraNode: SCNNode?
    private var charNode = SCNNode()
    private var doorNode: SCNNode?
    private var ballNodes: [String: SCNNode] = [:]
    private var loaded = false

    @Published var fps: Double = 0
    weak var view: SCNView?
    private let fpsLock = NSLock()
    private var frameCount = 0
    private var fpsWindowStart = CFAbsoluteTimeGetCurrent()

    func load(layoutURL: URL) {
        guard !loaded, let data = try? Data(contentsOf: layoutURL),
              let blob = try? JSONDecoder().decode(LayoutBlob.self, from: data) else { return }
        loaded = true

        scene.background.contents = NSColor(calibratedRed: 0.55, green: 0.72, blue: 0.95, alpha: 1)

        // Licht: Sonne + Ambient
        let sun = SCNNode()
        sun.light = SCNLight()
        sun.light?.type = .directional
        sun.light?.castsShadow = true
        sun.light?.shadowRadius = 2
        sun.light?.shadowColor = NSColor(white: 0, alpha: 0.35)
        sun.light?.intensity = 1100
        sun.eulerAngles = SCNVector3(-CGFloat.pi / 3, -CGFloat.pi / 5, 0)
        scene.rootNode.addChildNode(sun)

        let ambient = SCNNode()
        ambient.light = SCNLight()
        ambient.light?.type = .ambient
        ambient.light?.intensity = 380
        ambient.light?.color = NSColor(calibratedWhite: 0.92, alpha: 1)
        scene.rootNode.addChildNode(ambient)

        for p in blob.primitives {
            let node = makeNode(p)
            let c = p.center
            node.position = SCNVector3(CGFloat(c[0]), CGFloat(c[2]), CGFloat(-c[1]))
            if let rz = p.rot_z_deg {
                node.eulerAngles.y = CGFloat(rz * .pi / 180.0)
            }
            if p.group == "char" {
                charNode.addChildNode(node)
            } else {
                scene.rootNode.addChildNode(node)
                if blob.dynamic.balls.contains(p.name) {
                    ballNodes[p.name] = node
                }
            }
        }

        // Tür: Knoten am Scharnier; Blatt um +Breite/2 in x versetzt, öffnet um +90° um y.
        let d = blob.dynamic.door
        let door = SCNNode()
        door.position = SCNVector3(CGFloat(d.hinge[0]), CGFloat(d.hinge[2]), CGFloat(-d.hinge[1]))
        let leafGeo = SCNBox(width: CGFloat(d.size[0]), height: CGFloat(d.size[2]), length: CGFloat(d.size[1]), chamferRadius: 0)
        leafGeo.firstMaterial?.diffuse.contents = color(d.color)
        leafGeo.firstMaterial?.roughness.contents = 0.7
        let leaf = SCNNode(geometry: leafGeo)
        leaf.position = SCNVector3(CGFloat(d.size[0] / 2.0), 0, 0)
        door.addChildNode(leaf)
        let knob = SCNNode(geometry: SCNSphere(radius: 0.05))
        knob.geometry?.firstMaterial?.diffuse.contents = NSColor(calibratedWhite: 0.05, alpha: 1)
        knob.position = SCNVector3(CGFloat(d.knob[0]), CGFloat(d.knob[2]), CGFloat(-d.knob[1]))
        leaf.addChildNode(knob)
        scene.rootNode.addChildNode(door)
        doorNode = door

        charNode.name = "char_root"
        scene.rootNode.addChildNode(charNode)

        // Kamera: Übersicht von Süden auf den Hof
        let cam = SCNNode()
        cam.camera = SCNCamera()
        cam.camera?.fieldOfView = 42
        cam.camera?.zNear = 0.1
        cam.camera?.zFar = 250
        cam.position = SCNVector3(0, 15.5, 16.5)
        cam.look(at: SCNVector3(0, 0.6, -1.5))
        scene.rootNode.addChildNode(cam)
        cameraNode = cam
    }

    private func color(_ c: [Double]) -> NSColor {
        func v(_ i: Int) -> CGFloat { i < c.count ? CGFloat(c[i]) : 0.5 }
        return NSColor(calibratedRed: v(0), green: v(1), blue: v(2), alpha: 1)
    }

    private func makeNode(_ p: LayoutBlob.Prim) -> SCNNode {
        let geo: SCNGeometry
        switch p.kind {
        case "box":
            let s = p.size ?? [1, 1, 1]
            geo = SCNBox(width: CGFloat(s[0]), height: CGFloat(s[2]), length: CGFloat(s[1]), chamferRadius: 0)
        case "sphere":
            geo = SCNSphere(radius: CGFloat(p.radius ?? 0.1))
        default:
            geo = SCNCylinder(radius: CGFloat(p.radius ?? 0.1), height: CGFloat(p.height ?? 1))
        }
        let mat = SCNMaterial()
        mat.diffuse.contents = color(p.color)
        mat.roughness.contents = 0.8
        geo.materials = [mat]
        let node = SCNNode(geometry: geo)
        node.name = p.name
        return node
    }

    /// Live-Zustand in die Szene übernehmen (0,1 s Überblendung → flüssige Bewegung).
    func apply(_ live: LiveState) {
        SCNTransaction.begin()
        SCNTransaction.animationDuration = 0.12
        charNode.position = SCNVector3(CGFloat(live.x), 0, CGFloat(-live.y))
        charNode.eulerAngles.y = CGFloat(-live.yaw * .pi / 180.0)
        let a = live.yaw * .pi / 180.0
        for (name, b) in live.balls {
            guard let node = ballNodes[name] else { continue }
            if b.support == "held" {
                node.position = SCNVector3(CGFloat(live.x + sin(a) * 0.35), 0.95, CGFloat(-(live.y + cos(a) * 0.35)))
            } else {
                node.position = SCNVector3(CGFloat(b.x), CGFloat(b.z), CGFloat(-b.y))
            }
        }
        doorNode?.eulerAngles.y = live.door_open ? CGFloat.pi / 2 : 0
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
            DispatchQueue.main.async { [weak self] in self?.fps = measured }
        }
    }
}
