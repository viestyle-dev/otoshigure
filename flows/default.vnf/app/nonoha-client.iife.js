"use strict";
var NonohaClient = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // src/index.ts
  var index_exports = {};
  __export(index_exports, {
    DataClient: () => DataClient,
    EnvError: () => EnvError,
    GraphClient: () => GraphClient,
    INSPECTOR_PROTOCOL: () => INSPECTOR_PROTOCOL,
    InspectorClient: () => InspectorClient,
    InspectorCloseCode: () => InspectorCloseCode,
    PortDataType: () => PortDataType,
    SampleFlag: () => SampleFlag,
    VIEW_SDK_VERSION: () => VIEW_SDK_VERSION,
    alternativeKinds: () => alternativeKinds,
    builtinViews: () => builtinViews,
    clearEnv: () => clearEnv,
    createViewHost: () => createViewHost,
    defaultViewTheme: () => defaultViewTheme,
    defineView: () => defineView,
    fetchEngineCapabilities: () => fetchEngineCapabilities,
    fetchEnvStatus: () => fetchEnvStatus,
    fetchPlugins: () => fetchPlugins,
    fetchViewManifest: () => fetchViewManifest,
    graphDataClient: () => graphDataClient,
    inputAccepts: () => inputAccepts,
    interpretValue: () => interpretValue,
    levelMeterView: () => levelMeterView,
    loadView: () => loadView,
    makeGraphEndpoint: () => makeGraphEndpoint,
    mountView: () => mountView,
    nameToPortDataType: () => nameToPortDataType,
    parsePortValuesBytes: () => parsePortValuesBytes,
    pluginViewsBase: () => pluginViewsBase,
    setEnv: () => setEnv,
    spectrogramView: () => spectrogramView,
    typeAccepts: () => typeAccepts
  });

  // src/types.ts
  var PortDataType = /* @__PURE__ */ ((PortDataType2) => {
    PortDataType2[PortDataType2["Bool"] = 0] = "Bool";
    PortDataType2[PortDataType2["Int8"] = 1] = "Int8";
    PortDataType2[PortDataType2["Uint8"] = 2] = "Uint8";
    PortDataType2[PortDataType2["Int16"] = 3] = "Int16";
    PortDataType2[PortDataType2["Uint16"] = 4] = "Uint16";
    PortDataType2[PortDataType2["Int32"] = 5] = "Int32";
    PortDataType2[PortDataType2["Uint32"] = 6] = "Uint32";
    PortDataType2[PortDataType2["Int64"] = 7] = "Int64";
    PortDataType2[PortDataType2["Uint64"] = 8] = "Uint64";
    PortDataType2[PortDataType2["Float32"] = 9] = "Float32";
    PortDataType2[PortDataType2["Float64"] = 10] = "Float64";
    PortDataType2[PortDataType2["Complex64"] = 11] = "Complex64";
    PortDataType2[PortDataType2["Complex128"] = 12] = "Complex128";
    PortDataType2[PortDataType2["String"] = 13] = "String";
    PortDataType2[PortDataType2["Any"] = 14] = "Any";
    return PortDataType2;
  })(PortDataType || {});
  var nameToPortDataType = {
    bool: 0 /* Bool */,
    i8: 1 /* Int8 */,
    u8: 2 /* Uint8 */,
    i16: 3 /* Int16 */,
    u16: 4 /* Uint16 */,
    i32: 5 /* Int32 */,
    u32: 6 /* Uint32 */,
    i64: 7 /* Int64 */,
    u64: 8 /* Uint64 */,
    f32: 9 /* Float32 */,
    f64: 10 /* Float64 */,
    c64: 11 /* Complex64 */,
    c128: 12 /* Complex128 */,
    str: 13 /* String */,
    any: 14 /* Any */
  };

  // src/port-parser.ts
  var textDecoder = new TextDecoder();
  function parsePortValuesBytes(dataView, offset, reuseFrom) {
    const values = [];
    const valueCount = dataView.getUint8(offset++);
    for (let i = 0; i < valueCount; ++i) {
      const dataType = dataView.getUint8(offset++);
      const ndim = dataView.getUint8(offset++);
      const shape = new Array(ndim + 1);
      let elementSize = 1;
      for (let j = 1; j < ndim + 1; ++j) {
        shape[j] = dataView.getUint16(offset);
        offset += 2;
        elementSize *= shape[j];
      }
      const dataSize = dataView.getUint32(offset);
      offset += 4;
      const prev = reuseFrom?.[i];
      switch (dataType) {
        case 9 /* Float32 */: {
          const length = dataSize / 4;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Float32Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getFloat32(offset + j * 4);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 10 /* Float64 */: {
          const length = dataSize / 8;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Float64Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getFloat64(offset + j * 8);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 1 /* Int8 */: {
          const value = new Int8Array(dataView.buffer, dataView.byteOffset + offset, dataSize);
          shape[0] = elementSize ? value.length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 2 /* Uint8 */:
        case 0 /* Bool */: {
          const value = new Uint8Array(dataView.buffer, dataView.byteOffset + offset, dataSize);
          shape[0] = elementSize ? value.length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 3 /* Int16 */: {
          const length = dataSize / 2;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Int16Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getInt16(offset + j * 2);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 4 /* Uint16 */: {
          const length = dataSize / 2;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Uint16Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getUint16(offset + j * 2);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 5 /* Int32 */: {
          const length = dataSize / 4;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Int32Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getInt32(offset + j * 4);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 6 /* Uint32 */: {
          const length = dataSize / 4;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new Uint32Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getUint32(offset + j * 4);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 7 /* Int64 */: {
          const length = dataSize / 8;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new BigInt64Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getBigInt64(offset + j * 8);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 8 /* Uint64 */: {
          const length = dataSize / 8;
          const value = prev && prev.dataType === dataType && prev.array.length === length ? prev.array : new BigUint64Array(length);
          for (let j = 0; j < length; ++j) {
            value[j] = dataView.getBigUint64(offset + j * 8);
          }
          shape[0] = elementSize ? length / elementSize : 0;
          values.push({ dataType, shape, array: value });
          break;
        }
        case 13 /* String */: {
          if (dataSize === 0) {
            shape[0] = 0;
            values.push({ dataType, shape, array: [] });
            break;
          }
          const stringData = textDecoder.decode(
            new Uint8Array(dataView.buffer, dataView.byteOffset + offset, dataSize)
          );
          const parts = stringData.split("\0");
          const strings = parts.slice(0, -1);
          shape[0] = elementSize ? strings.length / elementSize : 0;
          values.push({ dataType, shape, array: strings });
          break;
        }
      }
      offset += dataSize;
    }
    return [values, offset];
  }

  // src/graph-client.ts
  var GraphClient = class {
    constructor(engineGatewayUrl, graphName) {
      this.endpointSocket = null;
      this.onOutputCallbacks = [];
      this.onClosedCallbacks = [];
      this.textDecoder = new TextDecoder();
      this.textEncoder = new TextEncoder();
      this.outputBuffers = /* @__PURE__ */ new Map();
      this.engineGatewayUrl = engineGatewayUrl;
      this.graphName = graphName;
    }
    // --- WebSocket ---
    connect() {
      if (this.endpointSocket) return;
      const url = `ws://${this.engineGatewayUrl}/node-flow/graphs/${this.graphName}/endpoint/ws`;
      const socket = new WebSocket(url);
      socket.binaryType = "arraybuffer";
      socket.onmessage = (event) => {
        const arrayBuffer = event.data;
        const dataView = new DataView(arrayBuffer);
        const eventType = dataView.getUint8(0);
        if (eventType === 1) {
          let offset = 1;
          const portNameLength = dataView.getUint8(offset++);
          const portName = this.textDecoder.decode(
            new Uint8Array(arrayBuffer, offset, portNameLength)
          );
          offset += portNameLength;
          const reuseFrom = this.outputBuffers.get(portName);
          const [values, newOffset] = parsePortValuesBytes(dataView, offset, reuseFrom);
          offset = newOffset;
          this.outputBuffers.set(portName, values);
          const portData = { portName, values };
          for (let i = 0; i < this.onOutputCallbacks.length; ++i) {
            this.onOutputCallbacks[i](portData);
          }
        }
      };
      socket.onclose = (event) => {
        for (let i = 0; i < this.onClosedCallbacks.length; ++i) {
          this.onClosedCallbacks[i](event.wasClean);
        }
      };
      this.endpointSocket = socket;
    }
    close() {
      if (!this.endpointSocket) return;
      this.endpointSocket.close();
      this.endpointSocket = null;
    }
    dispatchInput(input) {
      if (!this.endpointSocket) return;
      const buffer = this.serializePortData(input);
      this.endpointSocket.send(buffer);
    }
    addOutputCallback(callback) {
      this.onOutputCallbacks.push(callback);
    }
    removeOutputCallback(callback) {
      const index = this.onOutputCallbacks.indexOf(callback);
      if (index !== -1) {
        this.onOutputCallbacks.splice(index, 1);
      }
    }
    addClosedCallback(callback) {
      this.onClosedCallbacks.push(callback);
    }
    // --- REST API ---
    async fetchOutputValues(portName) {
      const url = `http://${this.engineGatewayUrl}/node-flow/graphs/${encodeURIComponent(this.graphName)}/outputs/${encodeURIComponent(portName)}/values`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Failed to fetch output values for '${portName}': ${res.status}`);
      const buf = await res.arrayBuffer();
      const [values] = parsePortValuesBytes(new DataView(buf), 0);
      return values;
    }
    // --- Serialization (private) ---
    serializePortData(input) {
      const preEncodedStrings = [];
      let totalLength = 1 + // eventType
      1 + // portNameLength
      input.portName.length + 1;
      for (let i = 0; i < input.values.length; i++) {
        const v = input.values[i];
        totalLength += 2;
        totalLength += 2 * (v.shape.length - 1);
        totalLength += 4;
        switch (v.dataType) {
          case 1 /* Int8 */:
          case 2 /* Uint8 */:
          case 0 /* Bool */:
            totalLength += v.array.length;
            break;
          case 3 /* Int16 */:
          case 4 /* Uint16 */:
            totalLength += 2 * v.array.length;
            break;
          case 9 /* Float32 */:
          case 5 /* Int32 */:
          case 6 /* Uint32 */:
            totalLength += 4 * v.array.length;
            break;
          case 10 /* Float64 */:
          case 7 /* Int64 */:
          case 8 /* Uint64 */:
            totalLength += 8 * v.array.length;
            break;
          case 13 /* String */: {
            const encoded = [];
            for (const s of v.array) {
              const enc = this.textEncoder.encode(s);
              encoded.push(enc);
              totalLength += enc.length + 1;
            }
            preEncodedStrings[i] = encoded;
            break;
          }
          default:
            throw new Error("Unsupported data type");
        }
      }
      const buffer = new ArrayBuffer(totalLength);
      const dataView = new DataView(buffer);
      const uint8View = new Uint8Array(buffer);
      let offset = 0;
      dataView.setUint8(offset++, 0);
      dataView.setUint8(offset++, input.portName.length);
      for (let i = 0; i < input.portName.length; i++) {
        dataView.setUint8(offset++, input.portName.charCodeAt(i));
      }
      dataView.setUint8(offset++, input.values.length);
      for (let i = 0; i < input.values.length; i++) {
        const value = input.values[i];
        dataView.setUint8(offset++, value.dataType);
        dataView.setUint8(offset++, value.shape.length - 1);
        for (let j = 1; j < value.shape.length; j++) {
          dataView.setUint16(offset, value.shape[j]);
          offset += 2;
        }
        switch (value.dataType) {
          case 9 /* Float32 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 4);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setFloat32(offset, value.array[j]);
              offset += 4;
            }
            break;
          }
          case 10 /* Float64 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 8);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setFloat64(offset, value.array[j]);
              offset += 8;
            }
            break;
          }
          case 1 /* Int8 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setInt8(offset++, value.array[j]);
            }
            break;
          }
          case 2 /* Uint8 */:
          case 0 /* Bool */: {
            const len = value.array.length;
            dataView.setUint32(offset, len);
            offset += 4;
            uint8View.set(value.array, offset);
            offset += len;
            break;
          }
          case 3 /* Int16 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 2);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setInt16(offset, value.array[j]);
              offset += 2;
            }
            break;
          }
          case 4 /* Uint16 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 2);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setUint16(offset, value.array[j]);
              offset += 2;
            }
            break;
          }
          case 5 /* Int32 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 4);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setInt32(offset, value.array[j]);
              offset += 4;
            }
            break;
          }
          case 6 /* Uint32 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 4);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setUint32(offset, value.array[j]);
              offset += 4;
            }
            break;
          }
          case 7 /* Int64 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 8);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setBigInt64(offset, value.array[j]);
              offset += 8;
            }
            break;
          }
          case 8 /* Uint64 */: {
            const len = value.array.length;
            dataView.setUint32(offset, len * 8);
            offset += 4;
            for (let j = 0; j < len; j++) {
              dataView.setBigUint64(offset, value.array[j]);
              offset += 8;
            }
            break;
          }
          case 13 /* String */: {
            const encoded = preEncodedStrings[i];
            let dataSize = 0;
            for (const enc of encoded) {
              dataSize += enc.length + 1;
            }
            dataView.setUint32(offset, dataSize);
            offset += 4;
            for (const enc of encoded) {
              uint8View.set(enc, offset);
              offset += enc.length;
              uint8View[offset++] = 0;
            }
            break;
          }
          default:
            throw new Error("Unsupported data type");
        }
      }
      return buffer;
    }
  };
  function makeGraphEndpoint(engineGatewayUrl, graphName) {
    return new GraphClient(engineGatewayUrl, graphName);
  }

  // src/view-sdk.ts
  var VIEW_SDK_VERSION = 1;
  function defineView(definition) {
    return { sdk: VIEW_SDK_VERSION, ...definition };
  }
  function parseType(type) {
    const match = /^([a-z0-9]+)(?:\[(.*)\])?$/.exec(type.trim());
    if (!match) return { dtype: type.trim(), dims: [] };
    return { dtype: match[1], dims: match[2] ? match[2].split("x") : [] };
  }
  function typeAccepts(pattern, portType) {
    if (pattern === "any") return true;
    const p = parseType(pattern);
    const t = parseType(portType);
    if (p.dtype !== "any" && p.dtype !== t.dtype) return false;
    if (p.dims.length === 1 && p.dims[0] === "*") return true;
    if (p.dims.length !== t.dims.length) return false;
    for (let i = 0; i < p.dims.length; ++i) {
      if (p.dims[i] !== "?" && p.dims[i] !== t.dims[i]) return false;
    }
    return true;
  }
  function inputAccepts(input, portType) {
    for (let i = 0; i < input.accepts.length; ++i) if (typeAccepts(input.accepts[i], portType)) return true;
    return false;
  }
  function withDefaults(view, settings) {
    const out = {};
    if (view.settings) for (const key in view.settings) out[key] = view.settings[key].default;
    if (settings) {
      for (const key in settings) if (settings[key] !== void 0) out[key] = settings[key];
    }
    return out;
  }
  function createViewHost(view, element, options) {
    if (view.sdk !== VIEW_SDK_VERSION) throw new Error(`view "${view.id}" needs view SDK ${view.sdk}, host has ${VIEW_SDK_VERSION}`);
    const listeners = /* @__PURE__ */ new Map();
    const report = options.onError ?? ((error) => console.error(`[view ${view.id}]`, error));
    let settings = withDefaults(view, options.settings);
    let theme = options.theme;
    const size = { width: options.size.width, height: options.size.height };
    let frame = null;
    const draws = [];
    let destroyed = false;
    const runFrame = () => {
      frame = null;
      const pending = draws.splice(0);
      for (let i = 0; i < pending.length; ++i) {
        try {
          pending[i]();
        } catch (error) {
          report(error);
        }
      }
    };
    const context = {
      onValues(input, callback) {
        const list = listeners.get(input) ?? [];
        listeners.set(input, list.concat(callback));
        return () => {
          const current = listeners.get(input);
          if (current) listeners.set(input, current.filter((c) => c !== callback));
        };
      },
      requestFrame(draw) {
        if (destroyed) return;
        if (draws.indexOf(draw) < 0) draws.push(draw);
        if (frame === null) frame = requestAnimationFrame(runFrame);
      },
      get settings() {
        return settings;
      },
      get theme() {
        return theme;
      },
      get size() {
        return size;
      },
      dispatch: options.dispatch
    };
    let instance;
    try {
      instance = view.mount(element, context);
    } catch (error) {
      report(error);
    }
    return {
      deliver(input, values) {
        const list = listeners.get(input);
        if (!list) return;
        for (let i = 0; i < list.length; ++i) {
          try {
            list[i](values);
          } catch (error) {
            report(error);
          }
        }
      },
      resize(width, height) {
        if (width === size.width && height === size.height) return;
        size.width = width;
        size.height = height;
        instance?.resize?.(width, height);
      },
      setSettings(next) {
        settings = withDefaults(view, next);
        instance?.settingsChanged?.(settings);
      },
      setTheme(next) {
        theme = next;
        instance?.themeChanged?.(next);
      },
      destroy() {
        destroyed = true;
        if (frame !== null) cancelAnimationFrame(frame);
        listeners.clear();
        try {
          instance?.destroy?.();
        } catch (error) {
          report(error);
        }
      }
    };
  }
  async function fetchPlugins(engineGatewayUrl) {
    const res = await fetch(`http://${engineGatewayUrl}/node-flow/plugins`);
    if (res.status === 404) return [];
    if (!res.ok) throw new Error(`plugins: HTTP ${res.status}`);
    return await res.json();
  }
  function pluginViewsBase(engineGatewayUrl, plugin) {
    if (!plugin.static) return null;
    return `http://${engineGatewayUrl}${plugin.static}views/`;
  }
  async function fetchViewManifest(viewsBase, rev) {
    const res = await fetch(`${viewsBase}manifest.json${rev ? `?rev=${rev}` : ""}`);
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`view manifest: HTTP ${res.status}`);
    return await res.json();
  }
  var moduleCache = /* @__PURE__ */ new Map();
  function loadView(url) {
    let pending = moduleCache.get(url);
    if (!pending) {
      pending = import(
        /* webpackIgnore: true */
        /* @vite-ignore */
        url
      ).then((mod) => {
        const view = mod.default;
        if (!view || typeof view.mount !== "function") throw new Error(`${url} has no default view export`);
        if (view.sdk !== VIEW_SDK_VERSION) throw new Error(`${url} needs view SDK ${view.sdk}; this host has ${VIEW_SDK_VERSION}`);
        return view;
      });
      pending.catch(() => moduleCache.delete(url));
      moduleCache.set(url, pending);
    }
    return pending;
  }

  // src/views/canvas.ts
  var pixelRatio = () => typeof devicePixelRatio === "number" && devicePixelRatio > 0 ? devicePixelRatio : 1;
  function createSurface(element, width, height) {
    const canvas = document.createElement("canvas");
    canvas.style.display = "block";
    element.appendChild(canvas);
    const g = canvas.getContext("2d");
    if (!g) throw new Error("2D canvas is not available");
    const state = { width: 0, height: 0, dpr: pixelRatio() };
    const apply = () => {
      const w = Math.max(1, Math.round(state.width * state.dpr));
      const h = Math.max(1, Math.round(state.height * state.dpr));
      canvas.style.width = `${state.width}px`;
      canvas.style.height = `${state.height}px`;
      if (canvas.width === w && canvas.height === h) return false;
      canvas.width = w;
      canvas.height = h;
      return true;
    };
    const surface = {
      canvas,
      g,
      get width() {
        return state.width;
      },
      get height() {
        return state.height;
      },
      get dpr() {
        return state.dpr;
      },
      setSize(w, h) {
        state.width = Math.max(0, w);
        state.height = Math.max(0, h);
        return apply();
      },
      syncPixelRatio() {
        const dpr = pixelRatio();
        if (dpr === state.dpr) return false;
        state.dpr = dpr;
        apply();
        return true;
      },
      begin() {
        g.setTransform(state.width > 0 ? canvas.width / state.width : 1, 0, 0, state.height > 0 ? canvas.height / state.height : 1, 0, 0);
      },
      destroy() {
        canvas.remove();
      }
    };
    surface.setSize(width, height);
    return surface;
  }
  function font(px, family, weight = 400) {
    return `${weight} ${px}px ${family}`;
  }

  // src/views/scales.ts
  var DB_FLOOR = -200;
  function powerToDb(power) {
    return power > 1e-20 ? 10 * Math.log10(power) : DB_FLOOR;
  }
  function amplitudeToDb(amplitude) {
    const a = amplitude < 0 ? -amplitude : amplitude;
    return a > 1e-10 ? 20 * Math.log10(a) : DB_FLOOR;
  }
  function log10PowerToDb(value) {
    const db = 10 * value;
    return db > DB_FLOOR ? db : DB_FLOOR;
  }
  function dbToUnit(db, minDb, maxDb) {
    if (!(maxDb > minDb)) return 0;
    const t = (db - minDb) / (maxDb - minDb);
    return t <= 0 ? 0 : t >= 1 ? 1 : t;
  }
  var clean = (x) => Number(x.toPrecision(12));
  function frequencyTicks(fMin, fMax, log, maxTicks) {
    const ticks = [];
    if (!(fMax > fMin) || maxTicks < 1) return ticks;
    if (log) {
      if (!(fMin > 0)) return ticks;
      const d0 = Math.floor(Math.log10(fMin));
      const d1 = Math.ceil(Math.log10(fMax));
      for (const mantissas of [[1, 2, 5], [1]]) {
        ticks.length = 0;
        for (let d = d0; d <= d1; ++d) {
          for (const m of mantissas) {
            const f = clean(m * Math.pow(10, d));
            if (f >= fMin * (1 - 1e-9) && f <= fMax * (1 + 1e-9)) ticks.push(f);
          }
        }
        if (ticks.length <= maxTicks) return ticks;
      }
      const stride = Math.ceil(ticks.length / maxTicks);
      return ticks.filter((_, i) => i % stride === 0);
    }
    const raw = (fMax - fMin) / maxTicks;
    const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
    let step = magnitude * 10;
    for (const m of [1, 2, 5, 10]) {
      if (m * magnitude >= raw) {
        step = m * magnitude;
        break;
      }
    }
    for (let f = Math.ceil(fMin / step) * step; f <= fMax * (1 + 1e-9); f += step) ticks.push(clean(f));
    return ticks;
  }
  function formatFrequency(f) {
    const a = Math.abs(f);
    if (a >= 1e3) return `${Number((f / 1e3).toFixed(a >= 1e4 ? 0 : 1))}k`;
    if (a >= 100) return String(Math.round(f));
    if (a >= 1) return String(Number(f.toFixed(1)));
    if (a === 0) return "0";
    return String(Number(f.toPrecision(2)));
  }
  function createRowMap() {
    return {
      rows: 0,
      bins: 0,
      lo: new Int32Array(0),
      hi: new Int32Array(0),
      frac: new Float32Array(0),
      uMin: 0,
      uMax: 0,
      log: false,
      u: new Float64Array(0)
    };
  }
  function fractionalBin(u, first, last, x) {
    if (x <= u[first]) return first;
    if (x >= u[last]) return last;
    let lo = first;
    let hi = last;
    while (hi - lo > 1) {
      const mid = lo + hi >> 1;
      if (u[mid] <= x) lo = mid;
      else hi = mid;
    }
    const span = u[hi] - u[lo];
    return span > 0 ? lo + (x - u[lo]) / span : lo;
  }
  function buildRowMap(map, rows, bins, freqs, log) {
    if (map.lo.length < rows) {
      map.lo = new Int32Array(rows);
      map.hi = new Int32Array(rows);
      map.frac = new Float32Array(rows);
    }
    if (map.u.length < bins) map.u = new Float64Array(bins);
    map.rows = rows;
    map.bins = bins;
    map.log = log;
    const u = map.u;
    let first = 0;
    for (let k = 0; k < bins; ++k) {
      const f = freqs ? freqs[k] : k;
      u[k] = log ? f > 0 ? Math.log10(f) : -Infinity : f;
    }
    if (log) while (first < bins - 1 && !(u[first] > -Infinity)) ++first;
    const last = bins - 1;
    map.uMin = bins > 0 ? u[first] : 0;
    map.uMax = bins > 0 ? u[last] : 0;
    const span = map.uMax - map.uMin;
    if (!(span > 0) || bins < 2) {
      for (let r = 0; r < rows; ++r) {
        map.lo[r] = Math.max(0, first);
        map.hi[r] = -1;
        map.frac[r] = 0;
      }
      return;
    }
    for (let r = 0; r < rows; ++r) {
      const a = map.uMin + span * r / rows;
      const b = map.uMin + span * (r + 1) / rows;
      const pa = fractionalBin(u, first, last, a);
      const pb = fractionalBin(u, first, last, b);
      if (pb - pa >= 1) {
        const lo = Math.round(pa);
        map.lo[r] = lo;
        map.hi[r] = r === rows - 1 ? bins : Math.min(bins, Math.max(lo + 1, Math.round(pb)));
        map.frac[r] = 0;
      } else {
        const pc = fractionalBin(u, first, last, (a + b) / 2);
        const lo = Math.min(last, Math.floor(pc));
        map.lo[r] = lo;
        map.hi[r] = -1;
        map.frac[r] = pc - lo;
      }
    }
  }
  function rowValue(map, values, offset, r) {
    const lo = map.lo[r];
    const hi = map.hi[r];
    let v = values[offset + lo];
    if (hi < 0) {
      const f = map.frac[r];
      if (f > 0 && lo + 1 < map.bins) v += (values[offset + lo + 1] - v) * f;
      return v;
    }
    for (let k = lo + 1; k < hi; ++k) {
      const x = values[offset + k];
      if (x > v) v = x;
    }
    return v;
  }
  function frequencyToUnit(map, f) {
    const x = map.log ? f > 0 ? Math.log10(f) : NaN : f;
    const span = map.uMax - map.uMin;
    return span > 0 ? (x - map.uMin) / span : NaN;
  }
  function accumulateBlock(data, channels, sumSq, peak) {
    const n = data.length - data.length % channels;
    let c = 0;
    for (let i = 0; i < n; ++i) {
      const x = data[i];
      if (x === x) {
        sumSq[c] += x * x;
        const a = x < 0 ? -x : x;
        if (a > peak[c]) peak[c] = a;
      }
      if (++c === channels) c = 0;
    }
    return n / channels;
  }
  function meterTickStep(minDb, lengthPx, minSpacing) {
    const range = Math.abs(minDb);
    for (const step of [1, 2, 3, 6, 10, 12, 20, 30, 60]) {
      if (lengthPx * step / range >= minSpacing) return step;
    }
    return range;
  }
  function meterTicks(minDb, step) {
    const ticks = [];
    if (!(step > 0) || !(minDb < 0)) return [0];
    for (let db = 0; db >= minDb - 1e-9; db -= step) ticks.push(db);
    return ticks;
  }
  function fallToward(current, target, dt, rate) {
    if (target >= current) return target;
    const next = current - rate * dt;
    return next > target ? next : target;
  }

  // src/views/settings.ts
  function readNumber(settings, key, fallback, min = -Infinity, max = Infinity) {
    const raw = settings[key];
    const value = typeof raw === "number" ? raw : typeof raw === "string" ? parseFloat(raw) : NaN;
    if (!isFinite(value)) return fallback;
    return value < min ? min : value > max ? max : value;
  }
  function readBoolean(settings, key, fallback) {
    const raw = settings[key];
    if (typeof raw === "boolean") return raw;
    if (raw === "true") return true;
    if (raw === "false") return false;
    return fallback;
  }
  function readString(settings, key, allowed, fallback) {
    const raw = settings[key];
    return typeof raw === "string" && allowed.indexOf(raw) >= 0 ? raw : fallback;
  }

  // src/views/level-meter.ts
  var HOT_DB = -6;
  var STALE_SECONDS = 0.3;
  function createMeterState(channels, minDb) {
    return {
      channels,
      rms: new Float32Array(channels).fill(minDb),
      peak: new Float32Array(channels).fill(minDb),
      hold: new Float32Array(channels).fill(minDb),
      holdLeft: new Float32Array(channels),
      clipLeft: new Float32Array(channels)
    };
  }
  function stepMeterChannel(m, c, rmsDb, peakDb, clipped, dt, fallRate, holdTime, minDb) {
    m.rms[c] = fallToward(m.rms[c], rmsDb > minDb ? rmsDb : minDb, dt, fallRate);
    const peak = m.peak[c] = fallToward(m.peak[c], peakDb > minDb ? peakDb : minDb, dt, fallRate);
    if (peak >= m.hold[c]) {
      m.hold[c] = peak;
      m.holdLeft[c] = holdTime;
    } else if (m.holdLeft[c] > 0) {
      m.holdLeft[c] = Math.max(0, m.holdLeft[c] - dt);
    } else {
      m.hold[c] = Math.max(peak, m.hold[c] - fallRate * dt);
    }
    m.clipLeft[c] = clipped ? holdTime : Math.max(0, m.clipLeft[c] - dt);
    return m.rms[c] > minDb || peak > minDb || m.hold[c] > minDb || m.clipLeft[c] > 0;
  }
  function sampleArray(value) {
    if (!value) return null;
    if (value.dataType === 9 /* Float32 */ || value.dataType === 10 /* Float64 */) return value.array;
    return null;
  }
  var now = () => typeof performance !== "undefined" ? performance.now() : Date.now();
  var levelMeterView = defineView({
    id: "level-meter",
    title: "Level meter",
    description: "Per-channel RMS and peak levels in dBFS with peak hold and a clip lamp.",
    inputs: [
      {
        name: "frames",
        accepts: ["f32", "f32[?]", "f32[?x?]", "f64", "f64[?]", "f64[?x?]"],
        description: "Audio samples: rows = samples, last axis = channels (a plain f32 stream is mono)"
      }
    ],
    settings: {
      decay: { type: "number", default: 1.5, description: "Seconds the peak hold stays; bars fall the whole scale in this time" },
      minDb: { type: "number", default: -60, description: "Bottom of the scale in dBFS" }
    },
    size: { width: 160, height: 220 },
    mount(element, ctx) {
      const surface = createSurface(element, ctx.size.width, ctx.size.height);
      const g = surface.g;
      let theme = ctx.theme;
      let decay = 1.5;
      let minDb = -60;
      let channels = 0;
      let meter = createMeterState(0, minDb);
      let sumSq = new Float64Array(0);
      let blockPeak = new Float32Array(0);
      let pendingFrames = 0;
      let targetRms = new Float32Array(0);
      let targetPeak = new Float32Array(0);
      let clipNow = new Uint8Array(0);
      let lastData = -Infinity;
      let lastFrame = now();
      let layoutDirty = true;
      let vertical = true;
      let x0 = 0;
      let x1 = 0;
      let y0 = 0;
      let y1 = 0;
      let length = 0;
      let slot = 0;
      let gap = 0;
      let showReadout = false;
      let tickUnits = new Float32Array(0);
      let tickLabels = [];
      let readoutKeys = new Int32Array(0);
      let readouts = [];
      let labelFont = "";
      let animating = false;
      const scale = document.createElement("canvas");
      const sg = scale.getContext("2d");
      if (!sg) throw new Error("2D canvas is not available");
      let scaleDirty = true;
      function setChannels(n) {
        channels = n;
        meter = createMeterState(n, minDb);
        sumSq = new Float64Array(n);
        blockPeak = new Float32Array(n);
        targetRms = new Float32Array(n).fill(minDb);
        targetPeak = new Float32Array(n).fill(minDb);
        clipNow = new Uint8Array(n);
        readoutKeys = new Int32Array(n).fill(2147483647);
        readouts = new Array(n).fill("");
        pendingFrames = 0;
        layoutDirty = true;
        scaleDirty = true;
      }
      function readSettings(settings) {
        decay = readNumber(settings, "decay", 1.5, 0.05, 30);
        const nextMin = readNumber(settings, "minDb", -60, -200, -6);
        if (nextMin !== minDb) {
          minDb = nextMin;
          setChannels(channels);
        }
        layoutDirty = true;
      }
      function layout() {
        layoutDirty = false;
        scaleDirty = true;
        const w = surface.width;
        const h = surface.height;
        const pad = 6;
        const lamp = 5;
        vertical = w <= h * 1.33;
        const n = Math.max(1, channels);
        if (vertical) {
          x0 = pad + 28;
          x1 = w - pad;
          slot = Math.max(0, (x1 - x0) / n);
          showReadout = slot >= 26 && h >= 90;
          y0 = pad + lamp + 3;
          y1 = h - pad - (showReadout ? 14 : 0);
          length = Math.max(0, y1 - y0);
        } else {
          y0 = pad;
          y1 = h - pad - 14;
          slot = Math.max(0, (y1 - y0) / n);
          showReadout = slot >= 10 && w >= 140;
          x0 = pad;
          x1 = w - pad - (showReadout ? 40 : 0) - lamp - 3;
          length = Math.max(0, x1 - x0);
        }
        gap = Math.min(8, slot * 0.2);
        const step = meterTickStep(minDb, length, vertical ? 16 : 28);
        const ticks = meterTicks(minDb, step);
        tickUnits = new Float32Array(ticks.length);
        tickLabels = ticks.map((db) => String(db));
        for (let i = 0; i < ticks.length; ++i) tickUnits[i] = dbToUnit(ticks[i], minDb, 0);
      }
      function span(to, u0, u1, c0, c1) {
        if (u1 <= u0) return;
        if (vertical) to.fillRect(c0, y1 - u1 * length, c1 - c0, (u1 - u0) * length);
        else to.fillRect(x0 + u0 * length, c0, (u1 - u0) * length, c1 - c0);
      }
      function bar(u, hotU, c0, c1) {
        g.fillStyle = theme.accent;
        span(g, 0, Math.min(u, hotU), c0, c1);
        if (u > hotU) {
          g.fillStyle = theme.series[1] ?? theme.accent;
          span(g, hotU, u, c0, c1);
        }
      }
      function drawScale(s) {
        scaleDirty = false;
        const canvas = surface.canvas;
        if (scale.width !== canvas.width || scale.height !== canvas.height) {
          scale.width = canvas.width;
          scale.height = canvas.height;
        }
        const w = surface.width;
        const h = surface.height;
        s.setTransform(w > 0 ? canvas.width / w : 1, 0, 0, h > 0 ? canvas.height / h : 1, 0, 0);
        s.globalAlpha = 1;
        s.fillStyle = theme.background;
        s.fillRect(0, 0, w, h);
        s.font = labelFont;
        const n = Math.max(1, channels);
        s.globalAlpha = 0.3;
        s.fillStyle = theme.grid;
        for (let c = 0; c < n; ++c) {
          const c0 = (vertical ? x0 : y0) + c * slot + gap / 2;
          span(s, 0, 1, c0, c0 + slot - gap);
        }
        s.globalAlpha = 1;
        s.fillStyle = theme.textMuted;
        s.strokeStyle = theme.grid;
        s.lineWidth = 1;
        s.beginPath();
        if (vertical) {
          s.textAlign = "right";
          s.textBaseline = "middle";
          for (let i = 0; i < tickUnits.length; ++i) {
            const y = Math.round(y1 - tickUnits[i] * length) + 0.5;
            s.moveTo(x0 - 4, y);
            s.lineTo(x0 - 1, y);
            s.fillText(tickLabels[i], x0 - 6, y);
          }
        } else {
          s.textAlign = "center";
          s.textBaseline = "top";
          for (let i = 0; i < tickUnits.length; ++i) {
            const x = Math.round(x0 + tickUnits[i] * length) + 0.5;
            s.moveTo(x, y1 + 1);
            s.lineTo(x, y1 + 4);
            s.fillText(tickLabels[i], Math.min(w - 10, Math.max(10, x)), y1 + 4);
          }
        }
        s.stroke();
        if (channels === 0) {
          s.textAlign = "center";
          s.textBaseline = "middle";
          s.fillText("Waiting for frames\u2026", w / 2, h / 2);
        }
      }
      function draw() {
        const t = now();
        const dt = Math.min(0.1, Math.max(0, (t - lastFrame) / 1e3));
        lastFrame = t;
        if (surface.syncPixelRatio()) layoutDirty = true;
        if (layoutDirty) layout();
        if (pendingFrames > 0) {
          for (let c = 0; c < channels; ++c) {
            targetRms[c] = amplitudeToDb(Math.sqrt(sumSq[c] / pendingFrames));
            targetPeak[c] = amplitudeToDb(blockPeak[c]);
            clipNow[c] = blockPeak[c] >= 1 ? 1 : 0;
            sumSq[c] = 0;
            blockPeak[c] = 0;
          }
          pendingFrames = 0;
        }
        const fresh = (t - lastData) / 1e3 < STALE_SECONDS;
        const fallRate = -minDb / decay;
        let moving = fresh;
        for (let c = 0; c < channels; ++c) {
          if (stepMeterChannel(meter, c, fresh ? targetRms[c] : minDb, fresh ? targetPeak[c] : minDb, clipNow[c] === 1, dt, fallRate, decay, minDb)) moving = true;
          clipNow[c] = 0;
        }
        if (scaleDirty && sg) drawScale(sg);
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.globalAlpha = 1;
        g.drawImage(scale, 0, 0);
        surface.begin();
        const hotU = dbToUnit(HOT_DB, minDb, 0);
        g.font = labelFont;
        for (let c = 0; c < channels; ++c) {
          const c0 = (vertical ? x0 : y0) + c * slot + gap / 2;
          const c1 = c0 + slot - gap;
          const peakU = dbToUnit(meter.peak[c], minDb, 0);
          const rmsU = dbToUnit(meter.rms[c], minDb, 0);
          g.globalAlpha = 0.35;
          bar(peakU, hotU, c0, c1);
          g.globalAlpha = 1;
          bar(rmsU, hotU, c0, c1);
          const holdU = dbToUnit(meter.hold[c], minDb, 0);
          if (holdU > 0) {
            g.fillStyle = theme.text;
            span(g, Math.max(0, holdU - 2 / Math.max(1, length)), holdU, c0, c1);
          }
          g.globalAlpha = meter.clipLeft[c] > 0 ? 1 : 0.3;
          g.fillStyle = meter.clipLeft[c] > 0 ? theme.series[1] ?? theme.accent : theme.grid;
          if (vertical) g.fillRect(c0, y0 - 8, c1 - c0, 5);
          else g.fillRect(x1 + 3, c0, 5, c1 - c0);
          g.globalAlpha = 1;
          if (showReadout) {
            const hold = meter.hold[c];
            const key = hold > minDb ? Math.round(hold * 10) : -2147483647;
            if (key !== readoutKeys[c]) {
              readoutKeys[c] = key;
              readouts[c] = hold > minDb ? (key / 10).toFixed(1) : "-\u221E";
            }
            g.fillStyle = theme.textMuted;
            if (vertical) {
              g.textAlign = "center";
              g.textBaseline = "top";
              g.fillText(readouts[c], (c0 + c1) / 2, y1 + 3);
            } else {
              g.textAlign = "left";
              g.textBaseline = "middle";
              g.fillText(readouts[c], x1 + 12, (c0 + c1) / 2);
            }
          }
        }
        animating = moving;
        if (animating) ctx.requestFrame(draw);
      }
      function wake() {
        if (!animating) lastFrame = now();
        ctx.requestFrame(draw);
      }
      readSettings(ctx.settings);
      labelFont = font(10, theme.fontFamily);
      const off = ctx.onValues("frames", (values) => {
        const value = values[0];
        const data = sampleArray(value);
        if (!value || !data || data.length === 0) return;
        const shape = value.shape;
        const n = shape.length >= 2 ? Math.max(1, shape[shape.length - 1]) : 1;
        if (n !== channels) setChannels(n);
        pendingFrames += accumulateBlock(data, n, sumSq, blockPeak);
        lastData = now();
        wake();
      });
      ctx.requestFrame(draw);
      return {
        resize(width, height) {
          surface.setSize(width, height);
          layoutDirty = true;
          wake();
        },
        settingsChanged(settings) {
          readSettings(settings);
          wake();
        },
        themeChanged(next) {
          theme = next;
          labelFont = font(10, theme.fontFamily);
          scaleDirty = true;
          wake();
        },
        destroy() {
          off();
          surface.destroy();
        }
      };
    }
  });

  // src/views/color.ts
  function hexByte(hex, i, short) {
    return short ? parseInt(hex[i] + hex[i], 16) : parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  function channel(text, scale) {
    const value = parseFloat(text);
    if (!isFinite(value)) return NaN;
    return text.endsWith("%") ? value / 100 * scale : value;
  }
  function parseColor(css) {
    const s = css.trim().toLowerCase();
    if (s === "transparent") return [0, 0, 0, 0];
    if (s[0] === "#") {
      const hex = s.slice(1);
      if (!/^[0-9a-f]+$/.test(hex)) return null;
      if (hex.length === 3 || hex.length === 4) {
        return [hexByte(hex, 0, true), hexByte(hex, 1, true), hexByte(hex, 2, true), hex.length === 4 ? hexByte(hex, 3, true) : 255];
      }
      if (hex.length === 6 || hex.length === 8) {
        return [hexByte(hex, 0, false), hexByte(hex, 1, false), hexByte(hex, 2, false), hex.length === 8 ? hexByte(hex, 3, false) : 255];
      }
      return null;
    }
    const match = /^rgba?\(([^)]*)\)$/.exec(s);
    if (!match) return null;
    const parts = match[1].split(/[\s,/]+/).filter(Boolean);
    if (parts.length < 3 || parts.length > 4) return null;
    const r = channel(parts[0], 255);
    const g = channel(parts[1], 255);
    const b = channel(parts[2], 255);
    const a = parts.length === 4 ? channel(parts[3], 1) * 255 : 255;
    if (!(isFinite(r) && isFinite(g) && isFinite(b) && isFinite(a))) return null;
    const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
    return [clamp(r), clamp(g), clamp(b), clamp(a)];
  }
  var probe = null;
  function resolveColor(css) {
    const parsed = parseColor(css);
    if (parsed) return parsed;
    if (typeof document !== "undefined") {
      if (!probe) probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
      if (probe) {
        probe.clearRect(0, 0, 1, 1);
        probe.fillStyle = "#808080";
        probe.fillStyle = css;
        probe.fillRect(0, 0, 1, 1);
        const d = probe.getImageData(0, 0, 1, 1).data;
        return [d[0], d[1], d[2], d[3]];
      }
    }
    return [128, 128, 128, 255];
  }
  function gradientLut(stops, size = 256, positions) {
    const lut = new Uint8ClampedArray(size * 4);
    const n = stops.length;
    if (n === 0) return lut;
    for (let i = 0; i < size; ++i) {
      const t = size > 1 ? i / (size - 1) : 0;
      let k = 0;
      while (k < n - 2 && t > (positions ? positions[k + 1] : (k + 1) / (n - 1))) ++k;
      const t0 = positions ? positions[k] : k / Math.max(1, n - 1);
      const t1 = positions ? positions[Math.min(k + 1, n - 1)] : (k + 1) / Math.max(1, n - 1);
      const a = stops[k];
      const b = stops[Math.min(k + 1, n - 1)];
      const f = t1 > t0 ? Math.max(0, Math.min(1, (t - t0) / (t1 - t0))) : 0;
      lut[i * 4] = a[0] + (b[0] - a[0]) * f;
      lut[i * 4 + 1] = a[1] + (b[1] - a[1]) * f;
      lut[i * 4 + 2] = a[2] + (b[2] - a[2]) * f;
      lut[i * 4 + 3] = a[3] + (b[3] - a[3]) * f;
    }
    return lut;
  }
  var VIRIDIS = [
    [68, 1, 84, 255],
    [72, 36, 117, 255],
    [65, 68, 135, 255],
    [53, 95, 141, 255],
    [42, 120, 142, 255],
    [33, 145, 140, 255],
    [34, 168, 132, 255],
    [68, 191, 112, 255],
    [122, 209, 81, 255],
    [189, 223, 38, 255],
    [253, 231, 37, 255]
  ];

  // src/views/spectrogram.ts
  var COLORMAPS = ["theme", "viridis"];
  var MAX_IMAGE_ROWS = 2048;
  function renderColumn(map, history, offset, pixels, start, stride, lut, minDb, maxDb) {
    const rows = map.rows;
    const top = (lut.length >> 2) - 1;
    for (let y = 0, o = start; y < rows; ++y, o += stride) {
      const v = rowValue(map, history, offset, rows - 1 - y);
      const i = v <= DB_FLOOR ? 0 : (dbToUnit(v, minDb, maxDb) * top + 0.5 | 0) << 2;
      pixels[o] = lut[i];
      pixels[o + 1] = lut[i + 1];
      pixels[o + 2] = lut[i + 2];
      pixels[o + 3] = lut[i + 3];
    }
  }
  function numericArray(value) {
    if (!value) return null;
    if (value.dataType === 9 /* Float32 */ || value.dataType === 10 /* Float64 */) return value.array;
    return null;
  }
  function rowsOf(value) {
    const shape = value.shape;
    if (shape.length >= 2) return { rows: shape[0], length: shape[shape.length - 1] };
    return { rows: 1, length: shape[0] ?? 0 };
  }
  var spectrogramView = defineView({
    id: "spectrogram",
    title: "Spectrogram",
    description: "Scrolling heatmap of spectra: each input row becomes one column, newest on the right.",
    inputs: [
      {
        name: "spectrum",
        accepts: ["f32[?]", "f64[?]"],
        description: "Power spectrum per row (linear power; log10 power with inputIsLog10)"
      },
      {
        name: "freqs",
        accepts: ["f32[?]", "f64[?]"],
        optional: true,
        description: "Frequency of each bin in Hz (labels the frequency axis)"
      }
    ],
    settings: {
      columns: { type: "number", default: 300, description: "History length (rows shown as columns)" },
      logFrequency: { type: "boolean", default: true, description: "Logarithmic frequency axis" },
      dbRange: { type: "number", default: 60, description: "Shown dynamic range in dB below the loudest value in view" },
      inputIsLog10: { type: "boolean", default: false, description: "Input is log10(power) instead of linear power" },
      colormap: { type: "string", default: "theme", enum: [...COLORMAPS], description: "theme: background to accent to text; or viridis" }
    },
    size: { width: 420, height: 220 },
    mount(element, ctx) {
      const surface = createSurface(element, ctx.size.width, ctx.size.height);
      const g = surface.g;
      const image = document.createElement("canvas");
      const ig = image.getContext("2d");
      const bar = document.createElement("canvas");
      bar.width = 1;
      bar.height = 256;
      const barg = bar.getContext("2d");
      if (!ig || !barg) throw new Error("2D canvas is not available");
      const barPixels = barg.createImageData(1, 256);
      const map = createRowMap();
      let theme = ctx.theme;
      let columns = 0;
      let logFrequency = true;
      let dbRange = 60;
      let inputIsLog10 = false;
      let colormap = "theme";
      let bins = 0;
      let history = new Float32Array(0);
      let colMax = new Float32Array(0);
      let head = 0;
      let filled = 0;
      let freqs = new Float64Array(0);
      let freqCount = 0;
      let lut = new Uint8ClampedArray(0);
      let pixels = null;
      let imageRows = 0;
      let layoutDirty = true;
      let rebake = true;
      let dirtyColumns = 0;
      let bakedTop = NaN;
      let hasData = false;
      const plot = { x: 0, y: 0, w: 0, h: 0 };
      let showBar = false;
      let tickY = new Float32Array(0);
      let tickLabels = [];
      let topLabel = "";
      let bottomLabel = "";
      let labelFont = "";
      function resetHistory() {
        history = new Float32Array(columns * bins);
        colMax = new Float32Array(columns).fill(DB_FLOOR);
        head = columns - 1;
        filled = 0;
        bakedTop = NaN;
        layoutDirty = true;
      }
      function readSettings(settings) {
        const nextColumns = Math.round(readNumber(settings, "columns", 300, 10, 4e3));
        const nextLog10 = readBoolean(settings, "inputIsLog10", false);
        const nextColormap = readString(settings, "colormap", COLORMAPS, "theme");
        const nextLogFrequency = readBoolean(settings, "logFrequency", true);
        dbRange = readNumber(settings, "dbRange", 60, 1, 300);
        const reset = nextColumns !== columns || nextLog10 !== inputIsLog10;
        const recolor = nextColormap !== colormap;
        if (nextLogFrequency !== logFrequency) layoutDirty = true;
        columns = nextColumns;
        inputIsLog10 = nextLog10;
        colormap = nextColormap;
        logFrequency = nextLogFrequency;
        if (reset) resetHistory();
        if (recolor) applyTheme();
        rebake = true;
      }
      function applyTheme() {
        labelFont = font(10, theme.fontFamily);
        lut = colormap === "viridis" ? gradientLut(VIRIDIS) : gradientLut([resolveColor(theme.background), resolveColor(theme.accent), resolveColor(theme.text)], 256, [0, 0.6, 1]);
        const d = barPixels.data;
        for (let y = 0; y < 256; ++y) {
          const i = 255 - y << 2;
          d[y * 4] = lut[i];
          d[y * 4 + 1] = lut[i + 1];
          d[y * 4 + 2] = lut[i + 2];
          d[y * 4 + 3] = 255;
        }
        barg.putImageData(barPixels, 0, 0);
        rebake = true;
      }
      function layout() {
        layoutDirty = false;
        rebake = true;
        const useFreqs = freqCount === bins && bins > 1;
        const left = useFreqs ? 36 : 6;
        showBar = surface.width >= 220;
        const right = showBar ? 46 : 6;
        plot.x = left;
        plot.y = 6;
        plot.w = Math.max(0, surface.width - left - right);
        plot.h = Math.max(0, surface.height - 12);
        const rows = Math.max(1, Math.min(MAX_IMAGE_ROWS, Math.round(plot.h * surface.dpr)));
        if (rows !== imageRows || !pixels || pixels.width !== columns) {
          imageRows = rows;
          image.width = Math.max(1, columns);
          image.height = rows;
          pixels = ig.createImageData(Math.max(1, columns), rows);
        }
        if (bins > 0) buildRowMap(map, imageRows, bins, useFreqs ? freqs : null, logFrequency);
        tickLabels = [];
        if (useFreqs && map.uMax > map.uMin) {
          const fMin = logFrequency ? Math.pow(10, map.uMin) : map.uMin;
          const fMax = logFrequency ? Math.pow(10, map.uMax) : map.uMax;
          const ticks = frequencyTicks(fMin, fMax, logFrequency, Math.max(2, Math.floor(plot.h / 18)));
          tickY = new Float32Array(ticks.length);
          for (let i = 0; i < ticks.length; ++i) {
            tickY[i] = plot.y + plot.h * (1 - frequencyToUnit(map, ticks[i]));
            tickLabels.push(formatFrequency(ticks[i]));
          }
        }
      }
      function currentTop() {
        let top = DB_FLOOR;
        for (let i = 0; i < columns; ++i) if (colMax[i] > top) top = colMax[i];
        return top;
      }
      function renderSlot(slot) {
        const top = bakedTop;
        renderColumn(map, history, slot * bins, pixels.data, slot * 4, columns * 4, lut, top - dbRange, top);
      }
      function renderAll() {
        rebake = false;
        dirtyColumns = 0;
        if (!pixels) return;
        pixels.data.fill(0);
        bakedTop = currentTop();
        if (bins > 0) {
          for (let age = 0; age < filled; ++age) renderSlot((head - age + columns) % columns);
        }
        ig.putImageData(pixels, 0, 0);
        topLabel = bakedTop > DB_FLOOR ? `${Math.round(bakedTop)} dB` : "";
        bottomLabel = bakedTop > DB_FLOOR ? `${Math.round(bakedTop - dbRange)}` : "";
      }
      function flushColumns() {
        const n = Math.min(dirtyColumns, columns);
        dirtyColumns = 0;
        if (n <= 0 || !pixels) return;
        const start = head - n + 1;
        if (start >= 0) {
          ig.putImageData(pixels, 0, 0, start, 0, n, imageRows);
        } else {
          ig.putImageData(pixels, 0, 0, 0, 0, head + 1, imageRows);
          ig.putImageData(pixels, 0, 0, columns + start, 0, -start, imageRows);
        }
      }
      function ingest(src, offset) {
        head = (head + 1) % columns;
        const base = head * bins;
        let max = DB_FLOOR;
        for (let k = 0; k < bins; ++k) {
          const v = src[offset + k];
          const db = inputIsLog10 ? log10PowerToDb(v) : powerToDb(v);
          history[base + k] = db;
          if (db > max) max = db;
        }
        colMax[head] = max;
        if (filled < columns) ++filled;
        if (!rebake && !layoutDirty) {
          renderSlot(head);
          ++dirtyColumns;
        }
      }
      function draw() {
        if (surface.syncPixelRatio()) layoutDirty = true;
        if (layoutDirty) layout();
        if (!rebake && filled > 0) {
          const top = currentTop();
          if (!(top <= bakedTop + 0.5 && top >= bakedTop - 3)) rebake = true;
        }
        if (rebake) renderAll();
        else flushColumns();
        surface.begin();
        const width = surface.width;
        const height = surface.height;
        g.fillStyle = theme.background;
        g.fillRect(0, 0, width, height);
        if (plot.w <= 0 || plot.h <= 0) return;
        g.font = labelFont;
        if (filled > 0 && columns > 0) {
          g.imageSmoothingEnabled = false;
          const colW = plot.w / columns;
          const older = columns - head - 1;
          if (older > 0) g.drawImage(image, head + 1, 0, older, imageRows, plot.x, plot.y, older * colW, plot.h);
          g.drawImage(image, 0, 0, head + 1, imageRows, plot.x + older * colW, plot.y, (head + 1) * colW, plot.h);
        } else {
          g.fillStyle = theme.textMuted;
          g.textAlign = "center";
          g.textBaseline = "middle";
          g.fillText(hasData ? "No spectrum rows" : "Waiting for spectrum\u2026", plot.x + plot.w / 2, plot.y + plot.h / 2);
        }
        g.strokeStyle = theme.grid;
        g.lineWidth = 1;
        g.strokeRect(plot.x - 0.5, plot.y - 0.5, plot.w + 1, plot.h + 1);
        if (tickLabels.length > 0) {
          g.fillStyle = theme.textMuted;
          g.textAlign = "right";
          g.textBaseline = "middle";
          g.beginPath();
          for (let i = 0; i < tickLabels.length; ++i) {
            const y = Math.round(tickY[i]) + 0.5;
            g.moveTo(plot.x - 4, y);
            g.lineTo(plot.x, y);
            g.fillText(tickLabels[i], plot.x - 6, Math.min(plot.y + plot.h - 5, Math.max(plot.y + 5, y)));
          }
          g.stroke();
        }
        if (showBar) {
          const x = plot.x + plot.w + 6;
          g.imageSmoothingEnabled = true;
          g.drawImage(bar, x, plot.y, 6, plot.h);
          g.strokeRect(x - 0.5, plot.y - 0.5, 7, plot.h + 1);
          g.fillStyle = theme.textMuted;
          g.textAlign = "left";
          g.textBaseline = "top";
          g.fillText(topLabel, x + 10, plot.y);
          g.textBaseline = "bottom";
          g.fillText(bottomLabel, x + 10, plot.y + plot.h);
        }
      }
      readSettings(ctx.settings);
      applyTheme();
      const offSpectrum = ctx.onValues("spectrum", (values) => {
        const value = values[0];
        const src = numericArray(value);
        if (!src) return;
        const { rows, length } = rowsOf(value);
        if (length <= 0 || rows <= 0 || src.length < rows * length) return;
        hasData = true;
        if (length !== bins) {
          bins = length;
          resetHistory();
        }
        for (let r = Math.max(0, rows - columns); r < rows; ++r) ingest(src, r * length);
        ctx.requestFrame(draw);
      });
      const offFreqs = ctx.onValues("freqs", (values) => {
        const value = values[0];
        const src = numericArray(value);
        if (!src) return;
        const { rows, length } = rowsOf(value);
        if (length <= 0 || rows <= 0 || src.length < rows * length) return;
        const offset = (rows - 1) * length;
        let same = length === freqCount;
        for (let k = 0; same && k < length; ++k) same = freqs[k] === src[offset + k];
        if (same) return;
        if (freqs.length < length) freqs = new Float64Array(length);
        for (let k = 0; k < length; ++k) freqs[k] = src[offset + k];
        freqCount = length;
        layoutDirty = true;
        ctx.requestFrame(draw);
      });
      ctx.requestFrame(draw);
      return {
        resize(width, height) {
          surface.setSize(width, height);
          layoutDirty = true;
          ctx.requestFrame(draw);
        },
        settingsChanged(settings) {
          readSettings(settings);
          ctx.requestFrame(draw);
        },
        themeChanged(next) {
          theme = next;
          applyTheme();
          ctx.requestFrame(draw);
        },
        destroy() {
          offSpectrum();
          offFreqs();
          surface.destroy();
        }
      };
    }
  });

  // src/views/index.ts
  var builtinViews = [spectrogramView, levelMeterView];

  // src/inspector-client.ts
  var INSPECTOR_PROTOCOL = 1;
  var InspectorCloseCode = {
    Disabled: 4403,
    NoGraph: 4404,
    TooMany: 4429
  };
  var FRAME_SAMPLE = 33;
  var HEADER_SIZE = 26;
  var SampleFlag = {
    /** Strides were applied to fit max_bytes (see `steps`). */
    Reduced: 1,
    /** The values hold every batch row since the last sample, not just the last. */
    BatchAll: 2,
    /** Values were cast (e.g. f64 to f32). */
    Cast: 4,
    /** Too large even after reduction: `values` is null. */
    Truncated: 8
  };
  async function fetchEngineCapabilities(engineGatewayUrl, init) {
    const res = await fetch(`http://${engineGatewayUrl}/node-flow/capabilities`, init);
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`capabilities: HTTP ${res.status}`);
    return await res.json();
  }
  var NO_STEPS = [];
  var DEFAULT_INTERVAL_MS = 200;
  var MAX_BACKOFF_MS = 1e4;
  function refKey(ref) {
    return `${ref.node}\0${ref.dir}\0${ref.port}`;
  }
  function watchKey(ref, o) {
    return `${refKey(ref)}\0${o.maxBytes ?? ""}|${o.batch ?? "last"}|${JSON.stringify(o.slice ?? null)}|${(o.autoStride ?? []).join(",")}|${o.cast ?? ""}`;
  }
  var InspectorClient = class {
    constructor(engineGatewayUrl, graphName, options = {}) {
      this.socket = null;
      this.wanted = false;
      this.backoffMs = 500;
      this.reconnectTimer = null;
      this.nextWatchId = 1;
      this.nextActivityId = 1;
      this.watchesByKey = /* @__PURE__ */ new Map();
      this.watchesById = /* @__PURE__ */ new Map();
      this.activityIntervalMs = 500;
      this.activityPorts = /* @__PURE__ */ new Map();
      this.activityById = /* @__PURE__ */ new Map();
      this.changedActivity = [];
      this.activityListeners = /* @__PURE__ */ new Set();
      this.statusListeners = /* @__PURE__ */ new Set();
      this.helloListeners = /* @__PURE__ */ new Set();
      this._status = { state: "idle", reasons: [] };
      /** Last status reported by the engine (restored when the page becomes visible). */
      this.engineStatus = { state: "ok", reasons: [] };
      this._hello = null;
      this.hidden = false;
      this.onVisibility = () => this.applyVisibility();
      this.engineGatewayUrl = engineGatewayUrl;
      this.graphName = graphName;
      this.options = {
        clientName: options.clientName ?? "nonoha-client-js",
        reconnect: options.reconnect ?? true,
        pauseWhenHidden: options.pauseWhenHidden ?? true
      };
      this.WebSocketImpl = options.WebSocketImpl;
    }
    get status() {
      return this._status;
    }
    /** The engine's hello (limits and loaded plugins), once connected. */
    get hello() {
      return this._hello;
    }
    // --- connection ------------------------------------------------------------------
    connect() {
      this.wanted = true;
      if (this.socket) return;
      if (this.options.pauseWhenHidden && typeof document !== "undefined") {
        document.addEventListener("visibilitychange", this.onVisibility);
        this.hidden = document.visibilityState === "hidden";
      }
      this.open();
    }
    close() {
      this.wanted = false;
      if (this.reconnectTimer !== null) {
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = null;
      }
      if (typeof document !== "undefined") {
        document.removeEventListener("visibilitychange", this.onVisibility);
      }
      const socket = this.socket;
      this.socket = null;
      if (socket) socket.close(1e3);
      this.setStatus({ state: "closed", reasons: [] });
    }
    open() {
      const Impl = this.WebSocketImpl ?? WebSocket;
      const url = `ws://${this.engineGatewayUrl}/node-flow/graphs/${encodeURIComponent(this.graphName)}/inspector/ws`;
      const socket = new Impl(url);
      socket.binaryType = "arraybuffer";
      this.socket = socket;
      this.setStatus({ state: "connecting", reasons: [] });
      socket.onopen = () => {
        this.backoffMs = 500;
        this.sendJson({ op: "hello", protocol: INSPECTOR_PROTOCOL, client: this.options.clientName });
        this.sendActivity();
        this.watchesById.forEach((watch) => this.sendWatch(watch));
        if (this.hidden) this.sendJson({ op: "pause" });
      };
      socket.onmessage = (event) => {
        const data = event.data;
        if (typeof data === "string") this.handleText(data);
        else this.handleSample(data);
      };
      socket.onclose = (event) => {
        if (this.socket !== socket) return;
        this.socket = null;
        this.handleClose(event.code);
      };
    }
    handleClose(code) {
      if (code === InspectorCloseCode.Disabled) {
        this.setStatus({ state: "disabled", reasons: [] });
        return;
      }
      if (code === InspectorCloseCode.NoGraph) {
        this.setStatus({ state: "no_graph", reasons: [] });
        return;
      }
      if (!this.wanted || !this.options.reconnect) {
        this.setStatus({ state: "closed", reasons: [] });
        return;
      }
      this.setStatus({ state: "connecting", reasons: code === InspectorCloseCode.TooMany ? ["too_many"] : [] });
      const delay = this.backoffMs;
      this.backoffMs = Math.min(MAX_BACKOFF_MS, this.backoffMs * 2);
      this.reconnectTimer = setTimeout(() => {
        this.reconnectTimer = null;
        if (this.wanted && !this.socket) this.open();
      }, delay);
    }
    applyVisibility() {
      const hidden = document.visibilityState === "hidden";
      if (hidden === this.hidden) return;
      this.hidden = hidden;
      this.sendJson({ op: hidden ? "pause" : "resume" });
      if (!this.socket) return;
      this.setStatus(hidden ? { state: "hidden", reasons: [] } : this.engineStatus);
    }
    /** Ask the engine to resume after it paused itself (e.g. after a load spike). */
    resume() {
      this.sendJson({ op: "resume" });
    }
    // --- watches ---------------------------------------------------------------------
    watch(ref, options, callbacks) {
      const key = watchKey(ref, options);
      let watch = this.watchesByKey.get(key);
      if (!watch) {
        const id = this.nextWatchId;
        this.nextWatchId = id >= 65535 ? 1 : id + 1;
        watch = {
          id,
          key,
          ref: { node: ref.node, dir: ref.dir, port: ref.port },
          options: { ...options },
          subscribers: [],
          intervalMs: Infinity,
          info: null,
          sample: { watchId: id, frameSeq: 0, sampleSeq: 0, dispatchCount: 0, t: 0, flags: 0, steps: NO_STEPS, values: null },
          previous: void 0
        };
        this.watchesByKey.set(key, watch);
        this.watchesById.set(id, watch);
      }
      const subscriber = { intervalMs: options.intervalMs ?? DEFAULT_INTERVAL_MS, callbacks };
      watch.subscribers = watch.subscribers.concat(subscriber);
      if (!this.updateInterval(watch) && watch.subscribers.length > 1) {
        this.sendJson({ op: "snapshot", id: watch.id });
      }
      if (watch.info) callbacks.onInfo?.(watch.info);
      const engineWatch = watch;
      return {
        ref: engineWatch.ref,
        setInterval: (intervalMs) => {
          subscriber.intervalMs = intervalMs;
          this.updateInterval(engineWatch);
        },
        snapshot: () => this.sendJson({ op: "snapshot", id: engineWatch.id }),
        unwatch: () => {
          const remaining = engineWatch.subscribers.filter((s) => s !== subscriber);
          if (remaining.length === engineWatch.subscribers.length) return;
          engineWatch.subscribers = remaining;
          if (remaining.length === 0) {
            this.watchesByKey.delete(engineWatch.key);
            this.watchesById.delete(engineWatch.id);
            this.sendJson({ op: "unwatch", id: engineWatch.id });
          } else {
            this.updateInterval(engineWatch);
          }
        }
      };
    }
    /** Send the watch when its shortest interval changed; returns whether it was sent. */
    updateInterval(watch) {
      let min = Infinity;
      const subscribers = watch.subscribers;
      for (let i = 0; i < subscribers.length; ++i) if (subscribers[i].intervalMs < min) min = subscribers[i].intervalMs;
      if (min === watch.intervalMs) return false;
      watch.intervalMs = min;
      this.sendWatch(watch);
      return true;
    }
    sendWatch(watch) {
      const o = watch.options;
      this.sendJson({
        op: "watch",
        id: watch.id,
        node: watch.ref.node,
        dir: watch.ref.dir,
        port: watch.ref.port,
        interval_ms: watch.intervalMs,
        max_bytes: o.maxBytes,
        batch: o.batch ?? "last",
        slice: o.slice ?? null,
        auto_stride: o.autoStride ?? [],
        cast: o.cast ?? null
      });
    }
    // --- activity --------------------------------------------------------------------
    /**
     * Set the ports whose activity is reported (e.g. the ports visible on
     * screen); [] stops activity. Unchanged ports keep their statistics.
     */
    setActivityPorts(refs, intervalMs = this.activityIntervalMs) {
      const keep = /* @__PURE__ */ new Set();
      for (const ref of refs) {
        const key = refKey(ref);
        keep.add(key);
        if (!this.activityPorts.has(key)) {
          const id = this.nextActivityId++;
          const port = {
            id,
            entry: { ref: { node: ref.node, dir: ref.dir, port: ref.port }, count: 0, hz: 0, age: null, dtype: null, shape: null, stats: null, last: null }
          };
          this.activityPorts.set(key, port);
          this.activityById.set(id, port);
        }
      }
      this.activityPorts.forEach((port, key) => {
        if (!keep.has(key)) {
          this.activityPorts.delete(key);
          this.activityById.delete(port.id);
        }
      });
      this.activityIntervalMs = intervalMs;
      this.sendActivity();
    }
    /** Latest activity of a port, if it is in the activity set. */
    activityOf(ref) {
      return this.activityPorts.get(refKey(ref))?.entry;
    }
    onActivity(listener) {
      this.activityListeners.add(listener);
      return () => this.activityListeners.delete(listener);
    }
    onStatus(listener) {
      this.statusListeners.add(listener);
      return () => this.statusListeners.delete(listener);
    }
    onHello(listener) {
      this.helloListeners.add(listener);
      return () => this.helloListeners.delete(listener);
    }
    sendActivity() {
      const ports = [];
      this.activityPorts.forEach(({ id, entry }) => {
        ports.push({ id, node: entry.ref.node, dir: entry.ref.dir, port: entry.ref.port });
      });
      this.sendJson({ op: "activity", interval_ms: this.activityIntervalMs, ports });
    }
    // --- messages --------------------------------------------------------------------
    sendJson(message) {
      const socket = this.socket;
      if (socket && socket.readyState === 1) socket.send(JSON.stringify(message));
    }
    setStatus(status) {
      this._status = status;
      this.statusListeners.forEach((listener) => listener(status));
    }
    handleText(text) {
      let message;
      try {
        message = JSON.parse(text);
      } catch {
        return;
      }
      switch (message.t) {
        case "activity":
          this.handleActivity(message.p);
          break;
        case "watch_ack": {
          const watch = this.watchesById.get(message.id);
          if (!watch) break;
          watch.info = { types: message.types ?? [], shape: message.shape ?? null };
          const info = watch.info;
          watch.subscribers.forEach((s) => s.callbacks.onInfo?.(info));
          break;
        }
        case "gone": {
          const watch = this.watchesById.get(message.id);
          if (watch) watch.subscribers.forEach((s) => s.callbacks.onGone?.());
          break;
        }
        case "status":
          this.engineStatus = {
            state: message.state,
            reasons: message.reasons ?? [],
            lagMs: message.lag_ms,
            intervalScale: message.interval_scale
          };
          if (!this.hidden) this.setStatus(this.engineStatus);
          break;
        case "hello":
          if (message.protocol !== INSPECTOR_PROTOCOL) {
            this.wanted = false;
            this.socket?.close(1e3);
            this.setStatus({ state: "unsupported", reasons: [`protocol ${message.protocol}`] });
            break;
          }
          this._hello = { protocol: message.protocol, limits: message.limits ?? {}, plugins: message.plugins ?? [] };
          this.engineStatus = { state: "ok", reasons: [] };
          this.setStatus(this.hidden ? { state: "hidden", reasons: [] } : this.engineStatus);
          const hello = this._hello;
          this.helloListeners.forEach((listener) => listener(hello));
          break;
        case "error": {
          const watch = message.id != null ? this.watchesById.get(message.id) : void 0;
          if (watch) watch.subscribers.forEach((s) => s.callbacks.onError?.(message.code, message.message));
          break;
        }
      }
    }
    handleActivity(rows) {
      const changed = this.changedActivity;
      changed.length = 0;
      for (let i = 0; i < rows.length; ++i) {
        const row = rows[i];
        const port = this.activityById.get(row[0]);
        if (!port) continue;
        const entry = port.entry;
        entry.count = row[1];
        entry.hz = row[2];
        entry.age = row[3];
        entry.dtype = row[4];
        entry.shape = row[5];
        entry.stats = row[6];
        entry.last = row[7];
        changed.push(entry);
      }
      if (changed.length === 0) return;
      this.activityListeners.forEach((listener) => listener(changed));
    }
    handleSample(buffer) {
      if (buffer.byteLength < HEADER_SIZE) return;
      const view = new DataView(buffer);
      if (view.getUint8(0) !== FRAME_SAMPLE) return;
      const frameSeq = view.getUint32(4);
      this.socket?.send('{"op":"ack","seq":' + frameSeq + "}");
      const watch = this.watchesById.get(view.getUint16(2));
      if (!watch) return;
      const sample = watch.sample;
      sample.frameSeq = frameSeq;
      sample.sampleSeq = view.getUint32(8);
      sample.dispatchCount = view.getUint32(12);
      sample.t = view.getFloat64(16);
      const flags = view.getUint8(24);
      sample.flags = flags;
      const slots = view.getUint8(25);
      let offset = HEADER_SIZE;
      if (slots === 0) {
        sample.steps = NO_STEPS;
      } else {
        const steps = new Array(slots);
        for (let s = 0; s < slots; ++s) {
          const n = view.getUint8(offset++);
          const dims = new Array(n);
          for (let d = 0; d < n; ++d) {
            dims[d] = view.getUint16(offset);
            offset += 2;
          }
          steps[s] = dims;
        }
        sample.steps = steps;
      }
      if (flags & SampleFlag.Truncated) {
        sample.values = null;
      } else {
        const [values] = parsePortValuesBytes(view, offset, watch.previous);
        watch.previous = values;
        sample.values = values;
      }
      const subscribers = watch.subscribers;
      for (let i = 0; i < subscribers.length; ++i) subscribers[i].callbacks.onSample(sample);
    }
  };

  // src/mount-view.ts
  function defaultViewTheme(isDark = true) {
    return isDark ? {
      isDark,
      background: "#111318",
      surface: "#1d2024",
      text: "#e2e2e9",
      textMuted: "#c4c6d0",
      grid: "#44474e",
      accent: "#b2c5ff",
      series: ["#7cb7ff", "#ffb870", "#7ad7a8", "#f48fb1", "#c5a3ff", "#ffe082", "#80deea", "#bcaaa4"],
      fontFamily: "system-ui, sans-serif"
    } : {
      isDark,
      background: "#ffffff",
      surface: "#f3f3fa",
      text: "#1a1b20",
      textMuted: "#44474e",
      grid: "#c4c6d0",
      accent: "#3450c3",
      series: ["#1565c0", "#e65100", "#2e7d32", "#ad1457", "#6a1b9a", "#f9a825", "#00838f", "#5d4037"],
      fontFamily: "system-ui, sans-serif"
    };
  }
  async function mountView(view, element, options) {
    const definition = typeof view === "string" ? await loadView(view) : view;
    const rect = element.getBoundingClientRect();
    const ownsGraph = !options.graphClient;
    const graph = options.graphClient ?? new GraphClient(options.engineGatewayUrl, options.graphName);
    const host = createViewHost(definition, element, {
      theme: options.theme ?? defaultViewTheme(true),
      settings: options.settings,
      size: { width: rect.width, height: rect.height },
      dispatch: (input, values) => graph.dispatchInput({ portName: input, values }),
      onError: options.onError
    });
    const byPort = /* @__PURE__ */ new Map();
    const watches = [];
    let inspector = null;
    for (const input in options.bindings) {
      const binding = options.bindings[input];
      if (typeof binding === "string") {
        byPort.set(binding, (byPort.get(binding) ?? []).concat(input));
      } else {
        if (!inspector) {
          inspector = new InspectorClient(options.engineGatewayUrl, options.graphName, { clientName: "nonoha-view" });
          inspector.connect();
        }
        const { watch, ...ref } = binding;
        watches.push(
          inspector.watch(ref, watch ?? { intervalMs: 100, batch: "last" }, {
            onSample: (sample) => {
              if (sample.values) host.deliver(input, sample.values);
            }
          })
        );
      }
    }
    const onOutput = (output) => {
      const inputs = byPort.get(output.portName);
      if (!inputs) return;
      for (let i = 0; i < inputs.length; ++i) host.deliver(inputs[i], output.values);
    };
    if (byPort.size > 0) {
      graph.addOutputCallback(onOutput);
      if (ownsGraph) graph.connect();
      byPort.forEach((inputs, port) => {
        graph.fetchOutputValues(port).then((values) => inputs.forEach((input) => host.deliver(input, values))).catch(() => {
        });
      });
    }
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver((entries) => {
      const box = entries[entries.length - 1].contentRect;
      host.resize(box.width, box.height);
    }) : null;
    observer?.observe(element);
    return {
      host,
      unmount() {
        observer?.disconnect();
        graph.removeOutputCallback(onOutput);
        if (ownsGraph) graph.close();
        watches.forEach((w) => w.unwatch());
        inspector?.close();
        host.destroy();
      }
    };
  }

  // src/interpret.ts
  var MIN_IMAGE_SIDE = 16;
  function interpretValue(dataType, shape) {
    if (dataType === 13 /* String */) return "text";
    if (dataType === 0 /* Bool */) return shape.length <= 2 ? "bool" : "grid";
    if (dataType === 11 /* Complex64 */ || dataType === 12 /* Complex128 */) return "other";
    const rank = shape.length - 1;
    const isU8 = dataType === 2 /* Uint8 */;
    if (rank <= 0) return "scalar";
    if (rank === 1) {
      if (shape[1] === 1) return "scalar";
      return isU8 ? "bytes" : "vector";
    }
    if (rank === 2) {
      if (isU8 && shape[1] >= MIN_IMAGE_SIDE && shape[2] >= MIN_IMAGE_SIDE) return "image";
      return "grid";
    }
    if (rank === 3) {
      const channels = shape[3];
      if (isU8 && (channels === 1 || channels === 3 || channels === 4)) return "image";
      return "other";
    }
    return "other";
  }
  function alternativeKinds(kind) {
    switch (kind) {
      case "image":
        return ["image", "grid"];
      case "grid":
        return ["grid", "vector"];
      case "vector":
        return ["vector", "grid"];
      case "bytes":
        return ["bytes", "vector"];
      default:
        return [kind];
    }
  }

  // src/data-client.ts
  async function parseErrorResponse(response) {
    try {
      return await response.json();
    } catch {
      const text = await response.text();
      return { detail: text || `HTTP ${response.status}` };
    }
  }
  function throwApiError(detail, code) {
    throw Object.assign(new Error(detail), { code });
  }
  var _DataClient = class _DataClient {
    constructor(engineGatewayUrl, basePath) {
      this.engineGatewayUrl = engineGatewayUrl;
      this.basePath = basePath.endsWith("/") ? basePath.slice(0, -1) : basePath;
    }
    buildUrl(path, raw) {
      const base = `http://${this.engineGatewayUrl}${this.basePath}/`;
      if (!path) {
        return raw ? `${base}?raw` : base;
      }
      const encoded = path.split("/").map(encodeURIComponent).join("/");
      const url = `${base}${encoded}`;
      return raw ? `${url}?raw` : url;
    }
    async fetchPath(path) {
      const response = await fetch(this.buildUrl(path));
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `HTTP ${response.status}`);
      }
      return response.json();
    }
    async fetchFileRaw(filePath) {
      const response = await fetch(this.buildUrl(filePath, true));
      if (!response.ok) {
        const text2 = await response.text();
        throw new Error(text2 || `HTTP ${response.status}`);
      }
      const blob = await response.blob();
      const text = await blob.text();
      return { text, blob };
    }
    async deletePath(path, options) {
      let url = this.buildUrl(path);
      if (options?.recursive) {
        url += (url.includes("?") ? "&" : "?") + "recursive=true";
      }
      const response = await fetch(url, { method: "DELETE" });
      if (!response.ok) {
        const err = await parseErrorResponse(response);
        throwApiError(err.detail, err.code);
      }
    }
    async createDirectory(path) {
      const url = this.buildUrl(path) + "?type=directory";
      const response = await fetch(url, { method: "PUT" });
      if (!response.ok) {
        const err = await parseErrorResponse(response);
        throwApiError(err.detail, err.code);
      }
      return response.json();
    }
    uploadFile(path, file, options) {
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        let url = this.buildUrl(path);
        if (options?.overwrite) {
          url += (url.includes("?") ? "&" : "?") + "overwrite=true";
        }
        xhr.open("PUT", url);
        if (options?.signal) {
          options.signal.addEventListener("abort", () => xhr.abort());
        }
        xhr.upload.addEventListener("progress", (e) => {
          if (e.lengthComputable && options?.onProgress) {
            options.onProgress(e.loaded, e.total);
          }
        });
        xhr.addEventListener("load", () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(JSON.parse(xhr.responseText));
          } else {
            try {
              const err = JSON.parse(xhr.responseText);
              reject(Object.assign(new Error(err.detail), { code: err.code }));
            } catch {
              reject(new Error(xhr.responseText || `HTTP ${xhr.status}`));
            }
          }
        });
        xhr.addEventListener("error", () => reject(new Error("Network error")));
        xhr.addEventListener("abort", () => reject(new Error("Upload aborted")));
        const formData = new FormData();
        formData.append("file", file);
        xhr.send(formData);
      });
    }
    async uploadFileResumable(path, file, options) {
      const chunkSize = options?.chunkSize ?? _DataClient.DEFAULT_CHUNK_SIZE;
      let uploadId = options?.resumeUploadId ?? "";
      let offset = 0;
      if (uploadId) {
        offset = await this.getUploadOffset(path, uploadId);
        if (offset === 0) uploadId = "";
      }
      if (!uploadId) {
        const init = await this.initResumableUpload(
          path,
          file.size,
          options?.overwrite ?? false
        );
        uploadId = init.upload_id;
      }
      while (offset < file.size) {
        if (options?.signal?.aborted) throw new Error("Upload aborted");
        const end = Math.min(offset + chunkSize, file.size);
        const chunk = await file.slice(offset, end).arrayBuffer();
        const result = await this.sendChunk(
          path,
          uploadId,
          offset,
          chunk,
          options?.signal
        );
        offset = result.received_offset;
        options?.onProgress?.(offset, file.size);
      }
      return this.completeResumableUpload(path, uploadId);
    }
    async initResumableUpload(path, size, overwrite) {
      let url = this.buildUrl(path) + "?upload=init";
      if (overwrite) url += "&overwrite=true";
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ size })
      });
      if (!response.ok) {
        const err = await parseErrorResponse(response);
        throwApiError(err.detail, err.code);
      }
      return response.json();
    }
    async sendChunk(path, uploadId, offset, chunk, signal) {
      const url = this.buildUrl(path) + `?upload_id=${encodeURIComponent(uploadId)}&offset=${offset}`;
      const response = await fetch(url, {
        method: "PUT",
        headers: { "Content-Type": "application/octet-stream" },
        body: chunk,
        signal
      });
      if (!response.ok) {
        const err = await parseErrorResponse(response);
        throwApiError(err.detail, err.code);
      }
      return response.json();
    }
    async completeResumableUpload(path, uploadId) {
      const url = this.buildUrl(path) + `?upload_id=${encodeURIComponent(uploadId)}&upload=complete`;
      const response = await fetch(url, { method: "POST" });
      if (!response.ok) {
        const err = await parseErrorResponse(response);
        throwApiError(err.detail, err.code);
      }
      return response.json();
    }
    async getUploadOffset(path, uploadId) {
      const url = this.buildUrl(path) + `?upload_id=${encodeURIComponent(uploadId)}`;
      const response = await fetch(url, { method: "HEAD" });
      if (!response.ok) return 0;
      return Number(response.headers.get("X-Upload-Offset") ?? "0");
    }
  };
  _DataClient.RESUMABLE_THRESHOLD = 10 * 1024 * 1024;
  _DataClient.DEFAULT_CHUNK_SIZE = 4 * 1024 * 1024;
  var DataClient = _DataClient;
  function graphDataClient(engineGatewayUrl, graphName) {
    return new DataClient(
      engineGatewayUrl,
      `/node-flow/graphs/${encodeURIComponent(graphName)}/data`
    );
  }

  // src/env-client.ts
  var EnvError = class extends Error {
    constructor(status, message) {
      super(message);
      this.status = status;
      this.name = "EnvError";
    }
  };
  async function requestEnv(url, init) {
    const res = await fetch(url, init);
    if (!res.ok) {
      let detail = "";
      try {
        const body = await res.json();
        if (typeof body.detail === "string") detail = body.detail;
      } catch {
      }
      throw new EnvError(res.status, detail || `HTTP ${res.status}`);
    }
    return await res.json();
  }
  function envUrl(engineGatewayUrl, name) {
    const base = `http://${engineGatewayUrl}/node-flow/env`;
    return name === void 0 ? base : `${base}/${encodeURIComponent(name)}`;
  }
  function fetchEnvStatus(engineGatewayUrl) {
    return requestEnv(envUrl(engineGatewayUrl));
  }
  function setEnv(engineGatewayUrl, name, value) {
    return requestEnv(envUrl(engineGatewayUrl, name), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value })
    });
  }
  function clearEnv(engineGatewayUrl, name) {
    return requestEnv(envUrl(engineGatewayUrl, name), { method: "DELETE" });
  }
  return __toCommonJS(index_exports);
})();
