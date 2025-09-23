<template>
  <div id="app">
    <h1>Three.js GLB Viewer</h1>
    <ThreeScene modelPath="/d1b194e8-6820-44f7-8852-b63ec571b4da.glb" :rotationSpeed="0.005" />
    <!-- 如果没有提供 modelPath，会显示默认立方体 -->
    <!-- <ThreeScene boxColor="red" :rotationSpeed="0.02" /> -->
  </div>
</template>

<script setup>
import ThreeScene from './components/ThreeScene.vue';
</script>

<style>
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-align: center;
  color: #2c3e50;
  margin-top: 60px;
}
</style>