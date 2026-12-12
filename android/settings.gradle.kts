// Bitwarden Organizer for Android.
// :core is plain Kotlin/JVM (the analysis engine, unit-tested on any JVM);
// :app is the Jetpack Compose UI. Set BWO_CORE_ONLY=1 to build/test only :core
// (no Android SDK needed).
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
    }
    plugins {
        id("com.android.application") version "9.3.2"
        id("org.jetbrains.kotlin.jvm") version "2.3.0"
        id("org.jetbrains.kotlin.plugin.serialization") version "2.3.0"
        id("org.jetbrains.kotlin.plugin.compose") version "2.3.0"
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
    }
}

rootProject.name = "BitwardenOrganizerAndroid"
include(":core")
if (System.getenv("BWO_CORE_ONLY") == null) {
    include(":app")
}
