package com.geotree.app.feature.leafassessment

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geotree.app.feature.help.HelpIcon
import com.geotree.app.feature.help.HelpTopic
import com.geotree.app.R

private val DetailIvory = Color(0xFFF5F1E6)
private val DetailSurface = Color(0xFFFFFDF7)
private val DetailForest = Color(0xFF173D2B)
private val DetailBody = Color(0xFF62665F)
private val DetailPaleSage = Color(0xFFE7EED7)
private val DetailDivider = Color(0xFFDED9C9)

/** Shared structured reference page for each existing Leaf condition route. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LeafConditionDetailScreen(condition: LeafCondition, onBack: () -> Unit, onOpenGuide: () -> Unit) {
    val info = LeafGuide.info(condition)
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(condition.label, color = DetailForest, fontWeight = FontWeight.SemiBold) },
                navigationIcon = {
                    IconButton(onClick = onBack, modifier = Modifier.testTag("leaf_detail_back")) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back to leaf conditions", tint = DetailForest)
                    }
                },
                actions = { HelpIcon(HelpTopic.LEAF_DETAIL, onOpenGuide = onOpenGuide) },
            )
        },
        containerColor = DetailIvory,
    ) { padding ->
      Box(Modifier.fillMaxSize().background(DetailIvory)) {
        Image(
            painter = painterResource(R.drawable.vane_leaf_detail_botanical_background),
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
            alpha = 0.25f,
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .navigationBarsPadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .padding(top = 8.dp, bottom = 20.dp)
                .testTag("leaf_condition_detail_${condition.key}"),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            ConditionPhoto(condition)
            Column(modifier = Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "TAMARIND LEAF GUIDE",
                    style = MaterialTheme.typography.labelMedium,
                    color = DetailForest,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    info.summary,
                    style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 28.sp),
                    color = DetailBody,
                )
            }
            Surface(
                color = DetailSurface,
                shape = RoundedCornerShape(20.dp),
                modifier = Modifier.fillMaxWidth().testTag("leaf_detail_sections"),
                border = androidx.compose.foundation.BorderStroke(1.dp, DetailDivider.copy(alpha = 0.7f)),
            ) {
                Column(modifier = Modifier.padding(horizontal = 18.dp, vertical = 2.dp)) {
                    info.sections.forEachIndexed { index, section ->
                        Column(modifier = Modifier.fillMaxWidth().padding(vertical = 18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Surface(color = DetailPaleSage, shape = CircleShape, modifier = Modifier.size(34.dp)) {
                                    Box(contentAlignment = Alignment.Center) {
                                        Icon(
                                            sectionIcon(index),
                                            contentDescription = null,
                                            tint = DetailForest,
                                            modifier = Modifier.size(18.dp),
                                        )
                                    }
                                }
                                Spacer(Modifier.width(12.dp))
                                Text(
                                    section.title,
                                    style = MaterialTheme.typography.titleMedium,
                                    color = DetailForest,
                                    fontWeight = FontWeight.SemiBold,
                                )
                            }
                            Spacer(Modifier.height(10.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                                section.paragraphs.forEach { paragraph ->
                                    Text(
                                        paragraph,
                                        style = MaterialTheme.typography.bodyMedium.copy(lineHeight = 24.sp),
                                        color = DetailBody,
                                    )
                                }
                            }
                        }
                        if (index < info.sections.lastIndex) HorizontalDivider(color = DetailDivider)
                    }
                }
            }
            Surface(
                color = DetailPaleSage,
                shape = RoundedCornerShape(18.dp),
                modifier = Modifier.fillMaxWidth().testTag("leaf_detail_note"),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 13.dp),
                    verticalAlignment = Alignment.Top,
                ) {
                    Icon(Icons.Default.Info, contentDescription = null, tint = DetailForest, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(10.dp))
                    Text(LEAF_GUIDE_NOTE, style = MaterialTheme.typography.bodySmall, color = DetailForest)
                }
            }
        }
      }
    }
}

@Composable
private fun ConditionPhoto(condition: LeafCondition) {
    val shape = RoundedCornerShape(20.dp)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(218.dp)
            .clip(shape)
            .testTag("leaf_detail_hero_${condition.key}"),
    ) {
        Image(
            painter = painterResource(condition.fieldImage),
            contentDescription = "Illustrative field image of a hand-held tamarind leaf for ${condition.label}",
            contentScale = ContentScale.Crop,
            alignment = Alignment.Center,
            modifier = Modifier.fillMaxSize(),
        )
        Box(
            Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        0f to Color.Transparent,
                        0.65f to Color.Transparent,
                        1f to Color(0x990B2418),
                    ),
                ),
        )
        Surface(
            color = Color(0xCC173D2B),
            contentColor = Color.White,
            shape = CircleShape,
            modifier = Modifier.align(Alignment.BottomStart).padding(12.dp),
        ) {
            Text(
                "Illustrative field image",
                style = MaterialTheme.typography.labelSmall,
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            )
        }
    }
}

@Composable
private fun sectionIcon(index: Int) = when (index) {
    0, 1, 2 -> Icons.Default.Search
    else -> Icons.Default.Info
}
