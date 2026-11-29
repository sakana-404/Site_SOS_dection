(function () {
  "use strict";

  function readJson(id) {
    const element = document.getElementById(id);
    return element ? JSON.parse(element.textContent) : [];
  }

  window.SOSMap = {
    cameras: readJson("initial-cameras"),
    events: readJson("initial-events"),
    leafMap: null,

    render: function () {
      const map = document.getElementById("map");
      if (!map) return;
      if (typeof L === "undefined") {
        map.textContent = "無法載入 OpenStreetMap；請確認網路可連線。";
        return;
      }

      if (!this.leafMap) {
        this.leafMap = L.map(map).setView([24.1800278, 120.6483056], 16);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 19,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        }).addTo(this.leafMap);

        L.rectangle([
          [24.1782778, 120.6465278],
          [24.1817778, 120.6500833]
        ], {
          color: "#2f6fed",
          weight: 2,
          fillOpacity: 0.05
        }).addTo(this.leafMap);
      } else {
        this.leafMap.eachLayer((layer) => {
          if (layer instanceof L.Marker || layer instanceof L.CircleMarker) {
            this.leafMap.removeLayer(layer);
          }
        });
      }

      this.cameras.forEach((camera) => {
        if (camera.latitude == null || camera.longitude == null) return;
        L.circleMarker([camera.latitude, camera.longitude], {
          radius: 8,
          color: "#ffffff",
          weight: 2,
          fillColor: "#2f6fed",
          fillOpacity: 1
        }).bindTooltip(camera.camera_id).addTo(this.leafMap);
      });

      this.events.slice(0, 20).forEach((event) => {
        if (event.latitude == null || event.longitude == null) return;
        L.circleMarker([event.latitude, event.longitude], {
          radius: 10,
          color: "#ffffff",
          weight: 2,
          fillColor: "#d14343",
          fillOpacity: 0.9
        }).bindTooltip(event.event_type + "：" + event.camera_id).addTo(this.leafMap);
      });

      this.leafMap.fitBounds([
        [24.1782778, 120.6465278],
        [24.1817778, 120.6500833]
      ]);
    }
  };

  window.SOSMap.render();
})();